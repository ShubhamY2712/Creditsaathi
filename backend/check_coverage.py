"""Check that the saved applicants cover every applicant type, loan type and decision path.

Usage: python check_coverage.py [API_BASE]
"""
import json
import sys
import urllib.request
from collections import Counter

API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
items = json.load(urllib.request.urlopen(f"{API}/applicants"))
T = lambda a: a["traditional"]["approved"]
C = lambda a: a["creditsaathi"]["approved"]
i = lambda a: a["inputs"]
tw = lambda a: a["traditional"]["why"]
cw = lambda a: a["creditsaathi"]["why"]["summary"]
cf = lambda a: a["creditsaathi"]["why"].get("cash_flow", "")

checks = {
    # applicant and loan types
    **{f"occupation: {o}": (lambda o: lambda a: i(a)["employment_type"] == o)(o) for o in (
        "Salaried - private company", "Salaried - government", "Self-employed - business owner",
        "Self-employed - professional", "Farmer", "Gig or daily-wage worker", "Homemaker", "Retired", "Student")},
    **{f"loan: {t}": (lambda t: lambda a: i(a)["loan_type"] == t)(t) for t in (
        "Two-wheeler loan", "Car loan", "Used vehicle loan", "Home loan", "Loan against property", "Gold loan",
        "Consumer durable loan", "Personal loan", "Education loan", "Business loan")},
    **{f"security: {c}": (lambda c: lambda a: i(a).get("collateral_type") == c)(c) for c in (
        "vehicle_2w", "vehicle_car", "vehicle_used", "home", "property_res", "property_com", "gold", "product", "fd",
        "insurance", "securities", "machinery", "none")},
    **{f"gender: {g}": (lambda g: lambda a: a["audit"]["gender"] == g)(g) for g in ("Woman", "Man", "Other", "Prefer not to say")},
    **{f"marital: {m}": (lambda m: lambda a: a["audit"]["marital_status"] == m)(m) for m in ("Single", "Married", "Divorced", "Widowed")},
    **{f"city: {t}": (lambda t: lambda a: a["audit"]["city_tier"] == t)(t) for t in ("Tier 1", "Tier 2", "Tier 3")},
    **{f"homemaker income: {h}": (lambda h: lambda a: i(a).get("home_income_source") == h)(h) for h in (
        "Home-based business (tiffin, tailoring, beauty, crafts)", "Tuition or coaching from home",
        "Self-help group (SHG) activity", "Rent from property", "Pension or family pension", "Interest on deposits",
        "Money sent by a family member")},
    "homemaker with no income": lambda a: i(a)["employment_type"] == "Homemaker" and not i(a)["monthly_income"],
    **{f"farm land: {o}": (lambda o: lambda a: i(a).get("farm_land_ownership") == o)(o) for o in ("Owned", "Leased", "Owned and leased")},
    "farmer with KCC": lambda a: i(a).get("has_kcc"),
    "age under 21": lambda a: a["age"] < 21, "age 60+": lambda a: a["age"] >= 60,
    # credit file
    "no credit history": lambda a: i(a)["no_credit_history"],
    "CIBIL below 650": lambda a: (i(a)["bureau_score"] or 999) < 650,
    "CIBIL 650-699": lambda a: 650 <= (i(a)["bureau_score"] or 0) < 700,
    "CIBIL 700-749": lambda a: 700 <= (i(a)["bureau_score"] or 0) < 750,
    "CIBIL 750+": lambda a: (i(a)["bureau_score"] or 0) >= 750,
    "card use over 30%": lambda a: (i(a).get("card_utilisation") or 0) > 30,
    "no PAN": lambda a: not i(a)["pan"],
    # loan rules
    "home LTV slab up to 30 lakh": lambda a: i(a)["loan_type"] == "Home loan" and i(a)["loan_amount"] <= 3e6,
    "home LTV slab 30-75 lakh": lambda a: i(a)["loan_type"] == "Home loan" and 3e6 < i(a)["loan_amount"] <= 7.5e6,
    "home LTV slab above 75 lakh": lambda a: i(a)["loan_type"] == "Home loan" and i(a)["loan_amount"] > 7.5e6,
    "gold tier up to 2.5 lakh": lambda a: i(a)["loan_type"] == "Gold loan" and i(a)["loan_amount"] <= 2.5e5,
    "gold tier 2.5-5 lakh": lambda a: i(a)["loan_type"] == "Gold loan" and 2.5e5 < i(a)["loan_amount"] <= 5e5,
    "gold tier above 5 lakh": lambda a: i(a)["loan_type"] == "Gold loan" and i(a)["loan_amount"] > 5e5,
    "education abroad": lambda a: i(a).get("edu_location") == "Abroad",
    "education above 7.5 lakh with security": lambda a: i(a)["loan_type"] == "Education loan" and i(a)["loan_amount"] > 7.5e5,
    "education with scholarship": lambda a: (i(a).get("edu_scholarship") or 0) > 0,
    "with co-applicant": lambda a: i(a)["has_co_applicant"],
    "with guarantor": lambda a: i(a).get("has_guarantor"),
    "business details given": lambda a: i(a).get("biz_turnover") is not None,
    # decisions
    "both approve": lambda a: T(a) and C(a), "only CreditSaathi approves": lambda a: C(a) and not T(a),
    "only Traditional approves": lambda a: T(a) and not C(a), "both decline": lambda a: not T(a) and not C(a),
    "Traditional: approved on co-applicant": lambda a: "on the co-applicant" in tw(a),
    "Traditional: approved with guarantor": lambda a: "with the guarantor" in tw(a),
    "CreditSaathi: approved on co-applicant": lambda a: "on the co-applicant" in cw(a),
    "CreditSaathi: approved with guarantor": lambda a: "with the guarantor" in cw(a),
    "CreditSaathi: approved on cash flow": lambda a: "on cash flow" in cw(a),
    "cash flow failed: bounces": lambda a: "bounced" in cf(a),
    "cash flow failed: balance": lambda a: "balance below" in cf(a),
    "cash flow failed: GST": lambda a: "GST returns filed" in cf(a),
    "cash flow failed: business under 2 years": lambda a: "under 2 years" in cf(a),
    "cash flow failed: score below 720": lambda a: "score below" in cf(a),
    "declined: CIBIL below 700": lambda a: "below the cut-off" in tw(a),
    "declined: no score, not salaried with PAN": lambda a: "only if they are salaried" in tw(a),
    "declined: EMIs over 50% of income": lambda a: "monthly income (limit 50%)" in tw(a) + cw(a),
    "declined: written off or settled": lambda a: "written off or settled" in tw(a) + cw(a),
    "declined: 90+ days late": lambda a: "90+ days late" in tw(a),
    "declined: two or more 30+ days late": lambda a: "30+ days late in the last 12 months" in tw(a),
    "declined: no income proof": lambda a: "no income proof" in tw(a),
    "declined: business under 3 years": lambda a: "banks usually ask for 3" in tw(a),
    "declined: no ITR for business loan": lambda a: "no income tax returns" in tw(a),
    "declined: no admission letter": lambda a: "admission letter" in tw(a) + cw(a),
    "declined: guarantor fails": lambda a: "guarantor (needed because" in tw(a) + cw(a),
    "transfer models shown (self-employed)": lambda a: a["transfer"] is not None,
}
missing, counts = [], {}
for name, f in checks.items():
    n = sum(1 for a in items if f(a))
    counts[name] = n
    if not n:
        missing.append(name)
print(f"{len(items)} applicants; Traditional approves {sum(map(T, items))}, CreditSaathi {sum(map(C, items))}")
for k, v in counts.items():
    print(f"{v:4d}  {k}")
print("\nMISSING:", missing or "none")
