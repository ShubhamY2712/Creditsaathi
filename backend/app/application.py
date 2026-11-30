"""Loan application -> model inputs, lender pricing and the policy checks a bank applies on top of a score.

The model (ml/artifacts) learned from two-wheeler loans, where the loan is a share of the vehicle's price
(loan-to-value). Every loan type here is described the same way: the loan as a share of what secures it.
Loans with no security (education loans up to Rs 7.5 lakh, business loans under a credit guarantee) count
as 100% loan-to-value.

Rates, LTV caps and tenures follow published Indian lender terms as of November 2026 (repo rate 5.50%);
sources are listed in README section 5.
"""
import re


def _ltv_gold(amount):  # RBI gold lending directions, in force from 1 April 2026
    return 85 if amount <= 250_000 else 80 if amount <= 500_000 else 75


def _ltv_home(amount):  # RBI housing loan LTV slabs
    return 90 if amount <= 3_000_000 else 80 if amount <= 7_500_000 else 75


# Collateral a lender takes: label, field label for its value, max LTV (number or function of the loan
# amount), interest range (% a year) when secured by it, and the noun used in "why" notes.
C = {
    "vehicle_2w": ("Two-wheeler, hypothecated to the lender", "On-road price of the two-wheeler", 95, (9.5, 24.0), "two-wheeler price"),
    "vehicle_car": ("Car, hypothecated to the lender", "On-road price of the car", 100, (7.45, 14.0), "car price"),
    "vehicle_used": ("Used vehicle, hypothecated to the lender", "Valuation of the vehicle", 80, (10.6, 18.0), "vehicle valuation"),
    "home": ("Mortgage of the home being bought", "Market value of the home", _ltv_home, (7.5, 13.2), "home value"),
    "property_res": ("Residential property (mortgage)", "Market value of the property", 70, (8.6, 14.0), "property value"),
    "property_com": ("Commercial property (mortgage)", "Market value of the property", 55, (9.5, 15.0), "property value"),
    "gold": ("Gold jewellery pledged", "Value of the gold", _ltv_gold, (9.0, 24.0), "gold value"),
    "product": ("Product financed, hypothecated to the lender", "Price of the product", 90, (12.0, 26.0), "product price"),
    "fd": ("Fixed deposit under lien", "Value of the fixed deposit", 90, (7.5, 9.5), "fixed deposit value"),
    "insurance": ("Life insurance policy assigned", "Surrender value of the policy", 90, (9.0, 12.0), "policy surrender value"),
    "securities": ("Shares or mutual funds pledged", "Value of the shares or funds", 50, (9.5, 14.0), "value of pledged investments"),
    "machinery": ("Business stock or machinery hypothecated", "Value of the stock or machinery", 75, (11.0, 18.0), "stock and machinery value"),
    "none": ("No collateral", None, None, None, None),
}

# Loan type -> allowed collateral (first is the default), rate range without collateral, tenure limits (months)
LOAN_TYPES = {
    "Two-wheeler loan": {"collateral": ["vehicle_2w"], "tenure": (12, 60)},
    "Car loan": {"collateral": ["vehicle_car"], "tenure": (12, 96)},
    "Used vehicle loan": {"collateral": ["vehicle_used"], "tenure": (12, 60)},
    "Home loan": {"collateral": ["home"], "tenure": (60, 360)},
    "Loan against property": {"collateral": ["property_res", "property_com"], "tenure": (12, 180)},
    "Gold loan": {"collateral": ["gold"], "tenure": (3, 36)},
    "Consumer durable loan": {"collateral": ["product"], "tenure": (3, 24)},
    "Personal loan": {"collateral": ["fd", "insurance", "securities", "gold", "property_res"], "tenure": (6, 60)},
    # Education loans up to Rs 7.5 lakh need no collateral (CGFSEL); above that, tangible security.
    "Education loan": {"collateral": ["none", "property_res", "fd"], "unsecured_rate": (8.0, 14.0), "tenure": (12, 180),
                       "collateral_free_up_to": 750_000},
    # Small business loans can be collateral-free under the CGTMSE credit guarantee.
    "Business loan": {"collateral": ["none", "machinery", "property_com"], "unsecured_rate": (14.0, 24.0), "tenure": (12, 84)},
}

# Banks want a loan repaid by roughly this age.
MAX_AGE_AT_END = {"Salaried": 60, "Self-employed": 65, "Not stated": 65}
MAX_AGE_RETIRED = 75
LAP_MAX_AGE = 70  # loan against property: before the eldest borrower turns 70
# Loans against gold, deposits, policies or shares are repaid from the security itself, so lenders don't cap them by age.
LIQUID = {"gold", "fd", "insurance", "securities"}


def max_ltv(collateral, amount):
    cap = C[collateral][2]
    return cap(amount) if callable(cap) else cap


def rate_range(loan_type, collateral):
    return C[collateral][3] if collateral != "none" else LOAN_TYPES[loan_type]["unsecured_rate"]


def price(loan_type, collateral, bureau_score, co_bureau_score=None):
    """Rate a lender would quote: low end of the range for strong credit reports, high end for weak ones.
    With no score of their own, an applicant is priced on the co-applicant's score if there is one."""
    lo, hi = rate_range(loan_type, collateral)
    score = bureau_score if bureau_score is not None else co_bureau_score
    if score is None:
        risk = 0.5
    else:
        risk = 0.05 if score >= 800 else 0.15 if score >= 750 else 0.35 if score >= 700 else 0.6 if score >= 650 else 0.85
    return round(lo + (hi - lo) * risk, 2)


def max_tenure(loan_type, employment_group, occupation, age_years, collateral="none"):
    """Longest tenure allowed: the product limit, and the loan must end by the age banks accept."""
    product_max = LOAN_TYPES[loan_type]["tenure"][1]
    if occupation == "Student" or collateral in LIQUID:
        return product_max  # repaid after the course, on the co-applicant's income
    limit = MAX_AGE_RETIRED if occupation == "Retired" else MAX_AGE_AT_END[employment_group]
    if loan_type == "Loan against property":
        limit = max(limit, LAP_MAX_AGE)
    return max(0, min(product_max, int((limit - age_years) * 12)))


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

CO_RELATIONS = ("Spouse", "Parent", "Sibling", "Son or daughter", "Other relative")
GUARANTOR_RELATIONS = ("Parent", "Sibling", "Spouse", "Son or daughter", "Other relative", "Friend", "Employer",
                       "Not related")

# Homemakers who earn: where the money comes from. Work done from home counts as self-employment for the model.
HOME_INCOME = {
    "Home-based business (tiffin, tailoring, beauty, crafts)": "Self-employed",
    "Tuition or coaching from home": "Self-employed",
    "Self-help group (SHG) activity": "Self-employed",
    "Rent from property": "Not stated",
    "Pension or family pension": "Not stated",
    "Interest on deposits": "Not stated",
    "Money sent by a family member": "Not stated",
}
RECEIVED_VIA = ("Bank transfer", "UPI", "Cash", "Cheque")


def employment_group(a):
    """The model's employment group. A homemaker earning from work at home is self-employed."""
    if a["employment_type"] == "Homemaker" and HOME_INCOME.get(a.get("home_income_source") or "") == "Self-employed":
        return "Self-employed"
    return EMPLOYMENT.get(a["employment_type"], a["employment_type"])

ID_DOCS = ("aadhaar", "pan", "voter_id", "driving_licence", "passport")
INCOME_DOCS = {
    "salary_slips": "Salary slips (last 3 months)",
    "form_16": "Form 16",
    "itr": "Income tax returns (last 2 years)",
    "bank_statement": "Bank statement (last 6 months)",
    "gst_or_udyam": "GST or Udyam registration",
    "rent_agreement": "Rent agreement",
    "pension_order": "Pension payment order",
    "land_record": "Land record (7/12, khatauni or patta)",
    "kcc_passbook": "Kisan Credit Card passbook",
    "payout_statement": "Platform payout statements (last 6 months)",
}
HISTORY_FIELDS = (
    "pri_total_loans", "pri_active_loans", "pri_overdue_loans", "pri_outstanding", "pri_sanctioned",
    "pri_disbursed", "pri_emi", "sec_total_loans", "sec_active_loans", "sec_overdue_loans", "sec_outstanding",
    "sec_sanctioned", "sec_disbursed", "sec_emi", "new_loans_6m", "missed_payment_loans_6m",
    "avg_loan_age_months", "credit_history_months", "enquiries",
)

PERSON_HISTORY = (
    "total_loans", "active_loans", "overdue_loans", "outstanding", "sanctioned", "disbursed", "new_loans_6m",
    "missed_payment_loans_6m", "late_30_12m", "late_90_24m", "written_off_settled", "avg_loan_age_months",
    "credit_history_months", "enquiries",
)
CO_HISTORY = tuple("co_" + f for f in PERSON_HISTORY)
G_HISTORY = tuple("g_" + f for f in PERSON_HISTORY)

# A guarantor pays only if the borrower defaults, so banks don't add their income to eligibility; they check the
# guarantor's credit and that they could pay. Banks ask for one when the borrower's repayment record or income is
# thin. No guarantor is asked for loans against gold, deposits, policies, shares or the vehicle or product bought,
# education loans up to Rs 7.5 lakh (CGFSEL) or collateral-free business loans (CGTMSE / Mudra).
NO_GUARANTOR_COLLATERAL = {"gold", "fd", "insurance", "securities", "vehicle_2w", "vehicle_car", "vehicle_used", "product"}
G_MIN_TRAD_SCORE = 650  # Traditional lends on a guarantor only to a borderline applicant: no score, or CIBIL 650-699

# Business loans. Banks usually ask for 3 years in business and 2 years of ITR (Bajaj Finance, IDFC First,
# Shriram Finance). CreditSaathi's cash-flow route reads bank statements and GST returns shared through the
# Account Aggregator (RBI added GSTN as a data provider in Nov 2022). Its thresholds are ours, set strict:
BANK_MIN_BUSINESS_YEARS = 3
CF_MIN_BUSINESS_YEARS = 2   # the lowest vintage published lenders accept (IndiaFilings: "at least 2 years")
CF_MIN_SCORE = 720          # guardrail: a cash-flow approval still needs a model score within 40 points of the line
BUSINESS = ("Self-employed - business owner", "Self-employed - professional")

# Education loans (IBA model scheme): no margin up to Rs 4 lakh, then 5% in India / 15% abroad; repayment
# starts after the course plus one year, and interest during that time is simple interest.
EDU_NO_MARGIN_UP_TO = 400_000
EDU_MARGIN = {"India": 0.05, "Abroad": 0.15}
EDU_GRACE_MONTHS = 12

MAX_FOIR = 50.0  # share of take-home income that all EMIs may take
TRAD_MAX_LATE_30 = 1  # Traditional declines from the second 30+ days late payment in 12 months


def emi(principal, annual_rate, months):
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / months
    return principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


def edu_max_loan(total_cost, scholarship, location, amount):
    """Largest education loan: the course cost less the student's share (margin); a scholarship counts
    towards that share."""
    margin = 0 if amount <= EDU_NO_MARGIN_UP_TO else EDU_MARGIN.get(location, 0) * total_cost
    return total_cost - max(margin, scholarship)


def moratorium_months(a):
    return a.get("edu_course_months", 0) + EDU_GRACE_MONTHS if a["loan_type"] == "Education loan" else 0


def loan_figures(a):
    """EMI, total EMIs after this loan, FOIR (% of income) and LTV, rounded for display.
    With a co-applicant, banks add both incomes and both sets of EMIs. Education loans add the simple
    interest of the moratorium to the amount repaid."""
    mor = moratorium_months(a)
    principal = a["loan_amount"] * (1 + a["interest_rate"] / 100 * mor / 12)
    new_emi = emi(principal, a["interest_rate"], a["tenure_months"])
    existing = (0 if a["no_credit_history"] else a["pri_emi"]) + a.get("co_existing_emi", 0)
    income = a["monthly_income"] + a.get("co_monthly_income", 0)
    foir = (existing + new_emi) / income * 100 if income else 999.0
    secured = bool(a.get("asset_value"))
    ltv = a["loan_amount"] / a["asset_value"] * 100 if secured else None
    def alone(p):  # could this person pay their own EMIs and this one from their own income?
        inc = a.get(p + "monthly_income", 0)
        return round((a.get(p + "existing_emi", 0) + new_emi) / inc * 100, 1) if inc else None
    return {"emi": round(new_emi), "total_emi": round(existing + new_emi), "foir": round(foir, 1),
            "ltv": round(ltv, 1) if ltv is not None else None, "secured": secured,
            "moratorium_months": mor, "repay_amount": round(principal),
            "co_foir": alone("co_") if a.get("has_co_applicant") else None,
            "g_foir": alone("g_") if a.get("has_guarantor") else None}


def model_form(a):
    """The 25-field form ml/artifacts/scorer.py expects."""
    form = {
        "name_tag": a["name_tag"], "date_of_birth": a["date_of_birth"], "state": a["state"],
        "gender": a["gender"], "homemaker": a["homemaker"],
        "employment_type": employment_group(a),
        "loan_amount": a["loan_amount"],
        "asset_cost": a["asset_value"] or a["loan_amount"],  # no collateral = 100% LTV
        **{d: a[d] for d in ID_DOCS},
        "no_credit_history": a["no_credit_history"], "bureau_score": a["bureau_score"],
    }
    for f in HISTORY_FIELDS:
        form[f] = 0 if a["no_credit_history"] else a[f]
    return form


def person_model_form(a, p):
    """A co-applicant (p="co_") or guarantor (p="g_") as the model sees a borrower: their own documents and
    credit report, this loan."""
    none = a[p + "no_credit_history"]
    form = {
        "name_tag": a[p + "name"], "date_of_birth": a["date_of_birth"], "state": a["state"], "gender": a["gender"],
        "homemaker": False, "employment_type": EMPLOYMENT[a[p + "occupation"]],
        "loan_amount": a["loan_amount"], "asset_cost": a["asset_value"] or a["loan_amount"],
        "aadhaar": a[p + "aadhaar"], "pan": a[p + "pan"], "voter_id": False, "driving_licence": False, "passport": False,
        "no_credit_history": none, "bureau_score": a[p + "bureau_score"],
    }
    own = {"pri_total_loans": "total_loans", "pri_active_loans": "active_loans", "pri_overdue_loans": "overdue_loans",
           "pri_outstanding": "outstanding", "pri_sanctioned": "sanctioned", "pri_disbursed": "disbursed",
           "pri_emi": "existing_emi", "new_loans_6m": "new_loans_6m",
           "missed_payment_loans_6m": "missed_payment_loans_6m", "avg_loan_age_months": "avg_loan_age_months",
           "credit_history_months": "credit_history_months", "enquiries": "enquiries"}
    for f in HISTORY_FIELDS:
        form[f] = 0 if none or f not in own else a[p + own[f]]
    return form


def guarantor_needed(a):
    """Why a bank would ask this applicant for a guarantor, or None."""
    coll = a.get("collateral_type") or "none"
    if coll in NO_GUARANTOR_COLLATERAL:
        return None
    if a["loan_type"] == "Education loan" and a["loan_amount"] <= LOAN_TYPES["Education loan"]["collateral_free_up_to"]:
        return None
    if a["loan_type"] == "Business loan" and coll == "none":
        return None
    thin = a["no_credit_history"] and not (a.get("has_co_applicant") and not a.get("co_no_credit_history"))
    if thin:
        return "the applicant has no credit history"
    if not any(a.get(d) for d in INCOME_DOCS):
        return "there is no income proof"
    return None


def _reword(reason, collateral):
    """The model's notes talk about vehicles; say what the security really is (or that there is none)."""
    m = re.match(r"(\d+) credit enquiries suggests", reason)
    if m:
        n = int(m.group(1))
        return f"{n} credit enquir{'y' if n == 1 else 'ies'} in the last 6 months"
    if reason.startswith(("vehicle cost of", "loan-to-value of")):
        if collateral == "none":
            return "no collateral against the loan"
        return reason.replace("vehicle cost", C[collateral][4])
    return reason


def reword_why(why, collateral):
    out = dict(why)
    for key in ("raised_score", "lowered_score"):
        seen, items = set(), []
        for r in why[key]:
            r = _reword(r, collateral)
            if r not in seen:
                seen.add(r)
                items.append(r)
        out[key] = items
    return out


def _bureau_fails(no_history, written_off, late_90, late_30, traditional, whose=""):
    """whose: "" for the applicant, "the co-applicant's " for the co-applicant."""
    on = f" on {whose}credit report" if whose else " on the credit report"
    tag = f" ({whose.strip()} report)" if whose else ""
    fails = []
    if not no_history and written_off > 0:
        fails.append(f"{written_off} account(s) written off or settled{on}")
    if traditional and not no_history:
        if late_90 > 0:
            fails.append(f"a payment 90+ days late in the last 24 months{tag}")
        if late_30 > TRAD_MAX_LATE_30:
            fails.append(f"{late_30} payments 30+ days late in the last 12 months{tag}")
    return fails


def _bank_checks(a, fig, traditional):
    """Reasons a lender declines regardless of score. Traditional adds stricter bureau and business rules."""
    fails = _bureau_fails(a["no_credit_history"], a["written_off_settled"], a["late_90_24m"], a["late_30_12m"],
                          traditional)
    if fig["foir"] > MAX_FOIR:
        fails.append(f"all EMIs would take {fig['foir']:.0f}% of monthly income (limit {MAX_FOIR:.0f}%)")
    if a["loan_type"] == "Education loan" and not a.get("edu_admission_letter"):
        fails.append("no admission letter from the institute")
    if traditional:
        if not any(a[d] for d in INCOME_DOCS):
            fails.append("no income proof (salary slips, Form 16, ITR or bank statement)")
        if a["loan_type"] == "Business loan":
            if a["years_in_work"] < BANK_MIN_BUSINESS_YEARS:
                fails.append(f"business running {a['years_in_work']} year(s); banks usually ask for "
                             f"{BANK_MIN_BUSINESS_YEARS}")
            if not a["itr"]:
                fails.append("no income tax returns for the last 2 years")
    return fails


def _can_carry(a, fig, p, traditional):
    """Could this co-applicant (p="co_") or guarantor (p="g_") pay alone? Their own income must cover their EMIs
    plus this one, and their credit report must pass the same bureau checks as the applicant's."""
    has = a.get("has_co_applicant") if p == "co_" else a.get("has_guarantor")
    f = fig[p + "foir"]
    if not has or f is None or f > MAX_FOIR:
        return False
    return not _bureau_fails(a[p + "no_credit_history"], a[p + "written_off_settled"], a[p + "late_90_24m"],
                             a[p + "late_30_12m"], traditional)


def cash_flow_ok(a, fig, score):
    """CreditSaathi's second look for business owners and professionals, from consented bank and GST data."""
    if a["employment_type"] not in BUSINESS or a.get("biz_bounces_6m") is None or a.get("biz_avg_balance") is None:
        return None
    reasons = []
    if score < CF_MIN_SCORE:
        reasons.append(f"score below {CF_MIN_SCORE}")
    if a["years_in_work"] < CF_MIN_BUSINESS_YEARS:
        reasons.append(f"business under {CF_MIN_BUSINESS_YEARS} years old")
    if not a["bank_statement"]:
        reasons.append("no bank statement")
    if a["biz_bounces_6m"] > 0:
        reasons.append(f"{a['biz_bounces_6m']} bounced payment(s) in 6 months")
    if a["biz_avg_balance"] < fig["emi"]:
        reasons.append("average bank balance below the new EMI")
    if a.get("biz_gst_registered") and a.get("biz_gst_months_filed", 0) < 12:
        reasons.append(f"GST returns filed for {a['biz_gst_months_filed']} of 12 months")
    return reasons


def apply_policy(a, result, co_result=None, g_result=None):
    """Combine model output with bank checks. Returns traditional, creditsaathi, transfer and loan figures.
    co_result / g_result: the co-applicant and guarantor scored as borrowers by the main model.

    Routes to approval when the applicant alone falls short, the same for every CreditSaathi model:
    - co-applicant: passes the system's rule and their own income covers the EMIs;
    - guarantor: only for a borderline applicant (Traditional: no score or CIBIL 650+; CreditSaathi: score 720+),
      the guarantor passes the system's rule and could pay the EMIs from their own income;
    - cash flow (CreditSaathi, business owners and professionals): see cash_flow_ok."""
    fig = loan_figures(a)
    collateral = a.get("collateral_type") or "none"
    g_needed = guarantor_needed(a)

    def guarantor_fails(traditional, g_ok_rule):
        """A guarantor the bank must have, but can't accept."""
        if not g_needed:
            return []
        if not (g_ok_rule and _can_carry(a, fig, "g_", traditional)):
            return [f"the guarantor (needed because {g_needed}) doesn't pass the checks"]
        return []

    # Traditional
    trad = result["traditional"]
    t_co = bool(co_result and co_result["traditional"]["approved"])
    t_g = bool(g_result and g_result["traditional"]["approved"])
    if not trad["approved"] and t_co and _can_carry(a, fig, "co_", True):
        co_score = a.get("co_bureau_score")
        basis = f"score {co_score} is at or above 700" if co_score else "is salaried with a PAN"
        trad = {"approved": True,
                "why": f"Approved on the co-applicant: the applicant doesn't pass the score rule, but the co-applicant's "
                       f"{basis} and their own income covers the EMIs ({fig['co_foir']:.0f}%)."}
    borderline = a["bureau_score"] is None or a["bureau_score"] >= G_MIN_TRAD_SCORE
    if not trad["approved"] and borderline and t_g and _can_carry(a, fig, "g_", True):
        g_score = a.get("g_bureau_score")
        basis = f"score {g_score} is at or above 700" if g_score else "is salaried with a PAN"
        trad = {"approved": True,
                "why": f"Approved with the guarantor: the applicant is borderline, the guarantor's {basis} and they "
                       f"could pay the EMI from their own income ({fig['g_foir']:.0f}%)."}
    trad_fails = _bank_checks(a, fig, traditional=True) + guarantor_fails(True, t_g)
    if trad["approved"] and trad_fails:
        trad = {"approved": False, "why": "Declined: " + "; ".join(trad_fails) + "."}
    elif not trad["approved"] and trad_fails:
        trad = {"approved": False, "why": trad["why"].rstrip(".") + ". Also: " + "; ".join(trad_fails) + "."}

    # CreditSaathi (main model and the two transfer models)
    co = co_result["creditsaathi"] if co_result else None
    g = g_result["creditsaathi"] if g_result else None
    cs_fails = _bank_checks(a, fig, traditional=False) + guarantor_fails(False, bool(g and g["approved"]))

    def decide(r, line):
        r = {**r, "model_approved": r["approved"]}  # the score alone, before lending routes and checks
        why = reword_why(r["why"], collateral)
        if co:
            why["co_applicant"] = {"score": co["score"], "approved": co["approved"]}
        if g:
            why["guarantor"] = {"score": g["score"], "approved": g["approved"]}
        if cs_fails:
            if r["approved"]:
                why["summary"] = f"Declined: the score {r['score']} clears the approval line, but " + "; ".join(cs_fails) + "."
            else:
                why["summary"] = why["summary"].rstrip(".") + ". Also: " + "; ".join(cs_fails) + "."
            return {**r, "approved": False, "why": why}
        if r["approved"]:
            return {**r, "why": why}
        if co and co["approved"] and _can_carry(a, fig, "co_", False):
            why["summary"] = (f"Approved on the co-applicant: the applicant's score {r['score']} is below the line of "
                              f"{line}, but the co-applicant scores {co['score']} and their own income covers the EMIs "
                              f"({fig['co_foir']:.0f}%).")
            return {**r, "approved": True, "why": why}
        if g and g["approved"] and r["score"] >= CF_MIN_SCORE and _can_carry(a, fig, "g_", False):
            why["summary"] = (f"Approved with the guarantor: score {r['score']} is below the line of {line} but at or "
                              f"above {CF_MIN_SCORE}, and the guarantor scores {g['score']} and could pay the EMI from "
                              f"their own income ({fig['g_foir']:.0f}%).")
            return {**r, "approved": True, "why": why}
        cf = cash_flow_ok(a, fig, r["score"])
        if cf == []:
            why["summary"] = (f"Approved on cash flow: score {r['score']} is below the line of {line} but at or above "
                              f"{CF_MIN_SCORE}, and the bank statement and GST returns show no bounced payments, a "
                              f"balance above the EMI and regular filing.")
            return {**r, "approved": True, "why": why}
        if cf:
            why["cash_flow"] = "Cash-flow check not met: " + "; ".join(cf) + "."
        return {**r, "why": why}

    def line_of(r):
        m = re.search(r"approval line of (\d+)", r["why"]["summary"])
        return int(m.group(1)) if m else 760

    cs = decide(result["creditsaathi"], line_of(result["creditsaathi"]))
    transfer = result["transfer"]
    if transfer:
        transfer = {k: decide(v, line_of(v)) for k, v in transfer.items()}
    return trad, cs, transfer, fig
