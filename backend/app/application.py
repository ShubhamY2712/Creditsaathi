"""Loan application -> model inputs, plus the lending policy checks a bank applies on top of a score.

The model (ml/artifacts) learned from two-wheeler loans and needs an asset value. Secured loans give the value
of their collateral; unsecured loans have none, so they count as 100% loan-to-value.
"""
import re

# name -> (secured, label for the asset value field, short noun used in "why" notes)
LOAN_TYPES = {
    "Two-wheeler loan": (True, "On-road price of the two-wheeler", "two-wheeler price"),
    "Car loan": (True, "On-road price of the car", "car price"),
    "Used vehicle loan": (True, "Valuation of the vehicle", "vehicle valuation"),
    "Home loan": (True, "Market value of the home", "home value"),
    "Loan against property": (True, "Market value of the property", "property value"),
    "Gold loan": (True, "Value of the gold pledged", "gold value"),
    "Consumer durable loan": (True, "Price of the product", "product price"),
    "Personal loan": (False, None, None),
    "Education loan": (False, None, None),
    "Business loan": (False, None, None),
}

# What the applicant does -> the employment group the model learned from
EMPLOYMENT = {
    "Salaried - private company": "Salaried",
    "Salaried - government": "Salaried",
    "Self-employed - business owner": "Self-employed",
    "Self-employed - professional": "Self-employed",
    "Farmer": "Self-employed",
    "Gig or daily-wage worker": "Self-employed",
    "Homemaker": "Not stated",
    "Retired": "Not stated",
    "Student": "Not stated",
}

CO_RELATIONS = ("Spouse", "Parent", "Sibling", "Son or daughter", "Other relative", "Guarantor (not related)")

ID_DOCS = ("aadhaar", "pan", "voter_id", "driving_licence", "passport")
INCOME_DOCS = {
    "salary_slips": "Salary slips (last 3 months)",
    "form_16": "Form 16",
    "itr": "Income tax returns (last 2 years)",
    "bank_statement": "Bank statement (last 6 months)",
    "gst_or_udyam": "GST or Udyam registration",
}
HISTORY_FIELDS = (
    "pri_total_loans", "pri_active_loans", "pri_overdue_loans", "pri_outstanding", "pri_sanctioned",
    "pri_disbursed", "pri_emi", "sec_total_loans", "sec_active_loans", "sec_overdue_loans", "sec_outstanding",
    "sec_sanctioned", "sec_disbursed", "sec_emi", "new_loans_6m", "missed_payment_loans_6m",
    "avg_loan_age_months", "credit_history_months", "enquiries",
)

MAX_FOIR = 50.0  # share of take-home income that all EMIs may take
TRAD_MAX_LATE_30 = 1  # Traditional declines from the second 30+ days late payment in 12 months


def emi(principal, annual_rate, months):
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / months
    return principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


def loan_figures(a):
    """New EMI, total EMIs after this loan, and FOIR (% of income), all rounded for display.
    With a co-applicant, banks add both incomes and both sets of EMIs."""
    new_emi = emi(a["loan_amount"], a["interest_rate"], a["tenure_months"])
    existing = (0 if a["no_credit_history"] else a["pri_emi"]) + a.get("co_existing_emi", 0)
    income = a["monthly_income"] + a.get("co_monthly_income", 0)
    foir = (existing + new_emi) / income * 100
    secured = LOAN_TYPES[a["loan_type"]][0]
    ltv = a["loan_amount"] / a["asset_value"] * 100 if secured else None
    return {"emi": round(new_emi), "total_emi": round(existing + new_emi), "foir": round(foir, 1),
            "ltv": round(ltv, 1) if ltv is not None else None, "secured": secured}


def model_form(a):
    """The 25-field form ml/artifacts/scorer.py expects."""
    secured = LOAN_TYPES[a["loan_type"]][0]
    form = {
        "name_tag": a["name_tag"], "date_of_birth": a["date_of_birth"], "state": a["state"],
        "gender": a["gender"], "homemaker": a["homemaker"],
        "employment_type": EMPLOYMENT[a["employment_type"]],
        "loan_amount": a["loan_amount"],
        "asset_cost": a["asset_value"] if secured else a["loan_amount"],  # unsecured = no collateral = 100% LTV
        **{d: a[d] for d in ID_DOCS},
        "no_credit_history": a["no_credit_history"], "bureau_score": a["bureau_score"],
    }
    for f in HISTORY_FIELDS:
        form[f] = 0 if a["no_credit_history"] else a[f]
    return form


def _reword(reason, loan_type):
    """The model's notes talk about vehicles; say what the asset really is (or that there is none)."""
    m = re.match(r"(\d+) credit enquiries suggests", reason)
    if m:
        n = int(m.group(1))
        return f"{n} credit enquir{'y' if n == 1 else 'ies'} in the last 6 months"
    secured, _, noun = LOAN_TYPES[loan_type]
    if reason.startswith(("vehicle cost of", "loan-to-value of")):
        if not secured:
            return "no collateral against the loan"
        return reason.replace("vehicle cost", noun)
    return reason


def reword_why(why, loan_type):
    out = dict(why)
    for key in ("raised_score", "lowered_score"):
        seen, items = set(), []
        for r in why[key]:
            r = _reword(r, loan_type)
            if r not in seen:
                seen.add(r)
                items.append(r)
        out[key] = items
    return out


def _bank_checks(a, fig, traditional):
    """Reasons a lender declines regardless of score. Traditional adds stricter bureau rules."""
    fails = []
    if not a["no_credit_history"] and a["written_off_settled"] > 0:
        fails.append(f"{a['written_off_settled']} account(s) written off or settled on the credit report")
    if fig["foir"] > MAX_FOIR:
        fails.append(f"all EMIs would take {fig['foir']:.0f}% of monthly income (limit {MAX_FOIR:.0f}%)")
    if traditional:
        if not any(a[d] for d in INCOME_DOCS):
            fails.append("no income proof (salary slips, Form 16, ITR or bank statement)")
        if not a["no_credit_history"]:
            if a["late_90_24m"] > 0:
                fails.append("a payment 90+ days late in the last 24 months")
            if a["late_30_12m"] > TRAD_MAX_LATE_30:
                fails.append(f"{a['late_30_12m']} payments 30+ days late in the last 12 months")
    return fails


def apply_policy(a, result):
    """Combine model output with bank checks. Returns traditional, creditsaathi, transfer and loan figures."""
    fig = loan_figures(a)
    loan_type = a["loan_type"]

    trad = result["traditional"]
    co_score = a.get("co_bureau_score")
    if not trad["approved"] and a["bureau_score"] is None and co_score and co_score >= 700:
        # Banks lend to thin-file students and first-time borrowers on the co-applicant's record.
        trad = {"approved": True,
                "why": f"Approved: no bureau score of their own, but the co-applicant's score {co_score} is at or above 700."}
    trad_fails = _bank_checks(a, fig, traditional=True)
    if trad["approved"] and trad_fails:
        trad = {"approved": False, "why": "Declined: " + "; ".join(trad_fails) + "."}
    elif not trad["approved"] and trad_fails:
        trad = {"approved": False, "why": trad["why"].rstrip(".") + ". Also: " + "; ".join(trad_fails) + "."}

    cs_fails = _bank_checks(a, fig, traditional=False)

    def model_decision(r):
        why = reword_why(r["why"], loan_type)
        if r["approved"] and cs_fails:
            why["summary"] = (f"Declined: the score {r['score']} clears the approval line, but "
                              + "; ".join(cs_fails) + ".")
            return {**r, "approved": False, "why": why}
        return {**r, "why": why}

    cs = model_decision(result["creditsaathi"])
    transfer = result["transfer"]
    if transfer:
        transfer = {k: model_decision(v) for k, v in transfer.items()}
    return trad, cs, transfer, fig
