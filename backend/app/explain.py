"""Plain reasons for each decision, and what the applicant can do about a decline.

Reasons follow what Indian lenders cite when they decline (low CIBIL score, EMIs too high for the income, recent
late payments, many enquiries, settled or written-off accounts, thin credit file, missing income proof, business
age). Advice is tailored to the applicant's work and the loan type. Built from the saved inputs and decisions, so
it never disagrees with them.
"""
import re

from .application import (
    BANK_MIN_BUSINESS_YEARS, C, CF_MIN_SCORE, EMPLOYMENT, INCOME_DOCS, MAX_FOIR, emi, max_ltv, max_tenure,
)

CUTOFF, LINE = 700, 760

# Income proof that fits each kind of work
PROOF = {
    "Salaried - private company": "salary slips for 3 months, Form 16 and the salary account statement",
    "Salaried - government": "salary slips for 3 months, Form 16 and the salary account statement",
    "Self-employed - business owner": "ITR for 2 years, 6 to 12 months of bank statements and GST or Udyam registration",
    "Self-employed - professional": "ITR for 2 years, 6 to 12 months of bank statements and the practice registration",
    "Farmer": "the land record (7/12, khatauni or patta), the Kisan Credit Card passbook and the bank passbook",
    "Gig or daily-wage worker": "platform payout statements and 6 months of bank statements showing the payouts",
    "Homemaker": "bank or UPI statements showing the income, Udyam registration for a home business, or the rent agreement or pension order",
    "Retired": "the pension payment order and the pension account statement",
    "Student": "the co-applicant's income proof (salary slips, ITR or bank statement)",
}
BUILD_RECORD = {
    "Farmer": "A Kisan Credit Card or a small gold loan repaid on time builds a CIBIL record within a year.",
    "Student": "A small secured credit card (against an FD) used lightly and paid in full builds a record before the loan starts.",
}
SECURITY_TIP = {
    "vehicle_2w": "Pay a larger down payment so the loan is a smaller share of the on-road price.",
    "vehicle_car": "Pay a larger down payment so the loan is a smaller share of the on-road price.",
    "vehicle_used": "Pay more upfront; used-vehicle loans are safest well below the valuation.",
    "home": "Put in a larger down payment; banks lend less than the RBI limit when the profile is weak.",
    "property_res": "Borrow a smaller share of the property's value.",
    "property_com": "Borrow a smaller share of the property's value.",
    "gold": "Pledge more gold or borrow less against it.",
    "product": "Pay more of the product's price upfront.",
    "fd": "Pledge a larger fixed deposit, or borrow less against it.",
    "insurance": "Borrow less against the policy's surrender value.",
    "securities": "Pledge more shares or funds, or borrow less.",
    "machinery": "Offer more stock or machinery as security, or borrow less.",
    "none": "Offer security such as a fixed deposit, gold or property; secured loans carry lower risk and lower rates.",
}


def _inr(x):
    """Rupees with Indian digit grouping: 12,34,567."""
    s = str(int(round(x)))
    if len(s) > 3:
        s = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", s[:-3]) + "," + s[-3:]
    return "₹" + s


def _affordable_amount(a, fig):
    """Largest loan whose EMI keeps all EMIs within the 50% limit, at the same rate and tenure."""
    income = a["monthly_income"] + a.get("co_monthly_income", 0)
    room = income * MAX_FOIR / 100 - (fig["total_emi"] - fig["emi"])
    if room <= 0:
        return 0
    per_rupee = emi(1, a["interest_rate"], a["tenure_months"])
    return int(room / per_rupee / 1000) * 1000


def _age(a):
    from datetime import date
    return (date.today() - date.fromisoformat(a["date_of_birth"])).days / 365.25


def _foir_tips(a, fig):
    tips = []
    amt = _affordable_amount(a, fig)
    if amt >= 5000:
        tips.append(f"Ask for about {_inr(amt)} instead; at this rate and tenure the EMIs would stay within 50% of income.")
    top = max_tenure(a["loan_type"], EMPLOYMENT.get(a["employment_type"], "Not stated"), a["employment_type"], _age(a),
                     a.get("collateral_type") or "none")
    if top > a["tenure_months"]:
        tips.append(f"Choose a longer tenure (up to {top} months for this applicant) to lower the EMI.")
    if fig["total_emi"] > fig["emi"]:
        tips.append("Close or prepay a running loan first; that EMI no longer counts.")
    if not a.get("has_co_applicant"):
        tips.append("Apply with an earning co-applicant (spouse or parent); banks add both incomes.")
    return tips


def _bureau_items(a):
    """Traditional: reasons are only the report items its rule declines on (settled or written-off accounts, a 90+
    days late payment, more than one 30+ days late payment). Overdue accounts, card use, enquiries and new loans pull
    the CIBIL score down, so they appear as things to fix."""
    reasons, tips = [], []
    if a["no_credit_history"]:
        return reasons, tips
    if a["written_off_settled"]:
        reasons.append(f"{a['written_off_settled']} account(s) shown as settled or written off on the credit report.")
        tips.append("Pay what is still due on the settled account and ask the lender to report it as \"Closed\"; keep the No Dues Certificate.")
    if a["late_90_24m"]:
        reasons.append("A payment 90 or more days late (DPD 90+) in the last 24 months; the bank allows none.")
        tips.append("Keep every account current; this mark counts against you until it is more than 24 months old.")
    if a["late_30_12m"] > 1:
        reasons.append(f"{a['late_30_12m']} payments 30 or more days late in the last 12 months; the bank allows one.")
    if a["late_30_12m"] or a["missed_payment_loans_6m"]:
        tips.append("Pay every EMI and card bill on time for the next 6 to 12 months; set up auto-debit (NACH) from the account your income comes into.")
    if a["pri_overdue_loans"]:
        due = f" ({_inr(a['amount_overdue'])})" if a.get("amount_overdue") else ""
        tips.append(f"Clear the overdue amount on {a['pri_overdue_loans']} account(s){due}; an overdue account weighs heavily on the CIBIL score.")
    if a.get("card_utilisation") is not None and a["card_utilisation"] > 30:
        tips.append(f"Bring credit card use from {a['card_utilisation']:.0f}% to under 30% of the limit by paying down balances.")
    if a["enquiries"] >= 3:
        tips.append(f"Stop applying to other lenders for about 6 months; {a['enquiries']} enquiries in 6 months lower the score.")
    if a["new_loans_6m"] >= 2:
        tips.append("Let recently opened loans run for 6 months with on-time payments before taking another.")
    return reasons, tips


def _policy_items(a, fig, traditional):
    """Lending checks that decline regardless of score."""
    reasons, tips = [], []
    income_word = "combined income" if a.get("has_co_applicant") else "income"
    if fig["foir"] > MAX_FOIR:
        reasons.append(f"All EMIs would take {fig['foir']:.0f}% of monthly {income_word}; lenders allow up to {MAX_FOIR:.0f}%.")
        tips += _foir_tips(a, fig)
    if a["loan_type"] == "Education loan" and not a.get("edu_admission_letter"):
        reasons.append("No admission letter from the institute yet.")
        tips.append("Apply once the institute issues the admission letter; banks need it with the fee schedule.")
    if traditional:
        if not any(a.get(d) for d in INCOME_DOCS):
            reasons.append("No income proof submitted.")
            tips.append(f"Submit {PROOF.get(a['employment_type'], 'income proof')}.")
        if a["loan_type"] == "Business loan":
            if a["years_in_work"] < BANK_MIN_BUSINESS_YEARS:
                reasons.append(f"Business has run {a['years_in_work']} year(s); most banks ask for {BANK_MIN_BUSINESS_YEARS}.")
                tips.append("Apply under PM Mudra (no minimum business age, collateral-free up to ₹20 lakh), or reapply after 3 years in business.")
            if not a["itr"]:
                reasons.append("No income tax returns for the last 2 years.")
                tips.append("File ITRs for two years, even if income is below the taxable limit; banks read business income from them.")
    return reasons, tips


def _model_items(why, a):
    """Turn the model's 'what lowered it' notes into reasons and tips."""
    reasons, tips = [], []
    coll = a.get("collateral_type") or "none"
    for note in why.get("lowered_score", []):
        n = note.lower()
        if "enquir" in n:
            reasons.append("Several recent credit enquiries.")
            tips.append("Avoid new loan or card applications for about 6 months.")
        elif "missed payment" in n:
            reasons.append("Recent missed payments.")
            tips.append("Keep every account paid on time for 6 months; recent behaviour weighs most.")
        elif "overdue" in n and "no overdue" not in n:
            reasons.append("An account is overdue now.")
            tips.append("Clear the overdue amount first.")
        elif "loan-to-value" in n or "no collateral" in n:
            reasons.append("The loan is a large share of what secures it." if coll != "none"
                           else "No security against the loan.")
            tips.append(SECURITY_TIP[coll])
        elif "loan amount" in n:
            reasons.append("The loan amount is high for this profile.")
            tips.append("Ask for a smaller amount; a first loan repaid well makes the next one easier.")
        elif any(k in n for k in ("thin record", "no credit history", "no loan history", "short credit history",
                                  "no past loan", "is short")):
            reasons.append("Little or no credit history to judge repayment from.")
            tips.append(BUILD_RECORD.get(a["employment_type"],
                                         "A small secured loan or a credit card against an FD, repaid on time for 6 to 12 months, builds a record."))
        elif "not provided" in n:
            doc = note.split(" not provided")[0]
            reasons.append(f"{doc[0].upper() + doc[1:]} not submitted.")
            tips.append(f"Submit the {doc}; complete KYC lowers risk.")
        elif "active loans" in n or "outstanding" in n or "repayment burden" in n:
            reasons.append("Existing loans already take up repayment capacity.")
            tips.append("Close or prepay a running loan before borrowing more.")
        elif "new loans" in n:
            reasons.append("Several loans opened recently.")
            tips.append("Wait 6 months before another loan.")
        elif "employment type" in n:
            reasons.append("Past borrowers with similar work defaulted more often.")
            if a["employment_type"].startswith("Self-employed"):
                tips.append("Share bank statements and GST returns through an Account Aggregator so CreditSaathi can check cash flow.")
    return reasons, tips


def _security_line(a, fig):
    coll = a.get("collateral_type") or "none"
    if coll == "none" or fig["ltv"] is None:
        return None
    cap = max_ltv(coll, a["loan_amount"])
    return f"Loan is {fig['ltv']:.0f}% of the {C[coll][1].lower()}, within the lender's limit of {cap}%."


def _cap(t):
    return t[0].upper() + t[1:] if t else t


def _dedupe(items):
    out = []
    for x in items:
        if x and x not in out:
            out.append(x)
    return out


def _approved(a, fig, first):
    lines = [first, f"EMIs take {fig['foir']:.0f}% of monthly {'combined ' if a.get('has_co_applicant') else ''}income, within the 50% limit."]
    lines.append(_security_line(a, fig))
    return _dedupe(lines)


def explain(a, fig, trad_approved, trad_why, cs):
    occ = a["employment_type"]
    score = a.get("bureau_score")

    # Traditional
    if trad_approved:
        first = _cap(trad_why.replace("Approved ", "", 1)) if "co-applicant" in trad_why or "guarantor" in trad_why else (
            f"CIBIL score {score} meets the bank's minimum of {CUTOFF}." if score
            else "No CIBIL score, but the applicant is salaried with a PAN, which this bank accepts.")
        trad = {"reasons": _approved(a, fig, first), "improve": []}
    else:
        reasons, tips = [], []
        if score is not None and score < CUTOFF:
            reasons.append(f"CIBIL score {score} is below the bank's minimum of {CUTOFF}.")
        elif score is None and "cut-off" not in trad_why and "score" in trad_why and EMPLOYMENT.get(occ) == "Salaried":
            reasons.append("No CIBIL score and no PAN; without a score this bank lends only to salaried applicants who give a PAN.")
            tips.append("Submit a PAN card; with it, a salaried applicant without a score qualifies under this bank's rule.")
        elif score is None and "cut-off" not in trad_why and "score" in trad_why:
            who = {"Farmer": "farmers", "Gig or daily-wage worker": "gig workers", "Homemaker": "homemakers",
                   "Student": "students", "Retired": "retired applicants"}.get(occ, "self-employed applicants")
            reasons.append(f"No CIBIL score; this bank lends without one only to salaried applicants with a PAN, not to {who}.")
            tips.append(BUILD_RECORD.get(occ, "Build a credit record: a small gold loan or a credit card against a fixed deposit, repaid on time for 6 to 12 months, gives a CIBIL score."))
            tips.append("Apply with a co-applicant who has a CIBIL score of 700 or more and income to cover the EMIs.")
            if not a.get("pan"):
                tips.append("Get a PAN card; it links loans to the credit record.")
        r2, t2 = _bureau_items(a)
        r3, t3 = _policy_items(a, fig, traditional=True)
        if "guarantor" in trad_why and "doesn't pass" in trad_why:
            r3.append("The guarantor doesn't pass the bank's checks.")
            t3.append("Bring a guarantor with a CIBIL score of 700 or more, a clean report and income that could cover the EMI.")
        if not tips and not t2 and score is not None and score < CUTOFF:
            t2.append("Check the CIBIL report for mistakes and raise a dispute on cibil.com if an account is wrong.")
        if a.get("collateral_type") in (None, "none") and a["loan_type"] in ("Personal loan", "Business loan"):
            t3.append("A loan against gold or a fixed deposit is decided mainly on the security and is easier to get meanwhile.")
        trad = {"reasons": _dedupe(reasons + r2 + r3), "improve": _dedupe(tips + t2 + t3)}

    # CreditSaathi
    why = cs["why"]
    s = cs["score"]
    if cs["approved"]:
        if why["summary"].startswith("Approved: score"):
            first = f"Score {s} clears the approval line of {LINE}."
        else:  # approved through a co-applicant, guarantor or cash flow
            first = _cap(why["summary"].replace("Approved ", "", 1))
        ups = [_cap(u) + "." for u in why.get("raised_score", []) if "no collateral" not in u][:2]
        out = {"reasons": _dedupe([first] + ups + _approved(a, fig, "")[1:]), "improve": []}
    else:
        reasons, tips = [], []
        fails_text = why["summary"]
        r3, t3 = _policy_items(a, fig, traditional=False)
        if "written off or settled" in fails_text:
            r3.insert(0, f"{a['written_off_settled']} account(s) settled or written off on the credit report.")
            t3.insert(0, "Pay what is still due on the settled account and ask the lender to report it as \"Closed\".")
        if "guarantor" in fails_text and "doesn't pass" in fails_text:
            r3.append("The guarantor doesn't pass the checks.")
            t3.append("Bring a guarantor with a clean credit report and income that could cover the EMI.")
        if s < LINE:
            reasons.append(f"Score {s} is {LINE - s} points below the approval line of {LINE}.")
            r4, t4 = _model_items(why, a)
        else:
            reasons.append(f"Score {s} clears the approval line of {LINE}, but the loan fails a lending check.")
            r4, t4 = [], []
        if why.get("cash_flow"):
            cf = why["cash_flow"].split(": ", 1)[-1].rstrip(".")
            reasons.append(f"Cash-flow check not met: {cf}.")
            if "bounced" in cf:
                t4.append("Avoid any bounced cheque or EMI for 6 months; keep a buffer in the account before EMI dates.")
            if "balance" in cf:
                t4.append("Keep the average bank balance above the EMI amount.")
            if "GST" in cf:
                t4.append("File GST returns every month.")
            if "under 2 years" in cf:
                t4.append("Reapply once the business is 2 years old, or apply under PM Mudra meanwhile.")
            if "score below" in cf:
                t4.append(f"The cash-flow route starts at a score of {CF_MIN_SCORE}; the steps above raise the score.")
        elif occ in ("Self-employed - business owner", "Self-employed - professional") and a.get("biz_bounces_6m") is None and s >= CF_MIN_SCORE:
            t4.append("Share the business bank statement and GST returns; CreditSaathi can approve scores from "
                      f"{CF_MIN_SCORE} on clean cash flow.")
        if not a.get("has_co_applicant") and s < LINE:
            t4.append("Applying with a co-applicant whose income covers the EMI lets CreditSaathi lend on them as well.")
        out = {"reasons": _dedupe(reasons + r3 + r4), "improve": _dedupe(t3 + t4)}
    return {"traditional": trad, "creditsaathi": out}
