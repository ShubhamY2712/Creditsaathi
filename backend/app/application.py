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
    """EMI, total EMIs after this loan, FOIR (% of income) and LTV, rounded for display.
    With a co-applicant, banks add both incomes and both sets of EMIs."""
    new_emi = emi(a["loan_amount"], a["interest_rate"], a["tenure_months"])
    existing = (0 if a["no_credit_history"] else a["pri_emi"]) + a.get("co_existing_emi", 0)
    income = a["monthly_income"] + a.get("co_monthly_income", 0)
    foir = (existing + new_emi) / income * 100 if income else 999.0
    secured = bool(a.get("asset_value"))
    ltv = a["loan_amount"] / a["asset_value"] * 100 if secured else None
    return {"emi": round(new_emi), "total_emi": round(existing + new_emi), "foir": round(foir, 1),
            "ltv": round(ltv, 1) if ltv is not None else None, "secured": secured}


def model_form(a):
    """The 25-field form ml/artifacts/scorer.py expects."""
    form = {
        "name_tag": a["name_tag"], "date_of_birth": a["date_of_birth"], "state": a["state"],
        "gender": a["gender"], "homemaker": a["homemaker"],
        "employment_type": EMPLOYMENT[a["employment_type"]],
        "loan_amount": a["loan_amount"],
        "asset_cost": a["asset_value"] or a["loan_amount"],  # no collateral = 100% LTV
        **{d: a[d] for d in ID_DOCS},
        "no_credit_history": a["no_credit_history"], "bureau_score": a["bureau_score"],
    }
    for f in HISTORY_FIELDS:
        form[f] = 0 if a["no_credit_history"] else a[f]
    return form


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
    collateral = a.get("collateral_type") or "none"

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
        why = reword_why(r["why"], collateral)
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
