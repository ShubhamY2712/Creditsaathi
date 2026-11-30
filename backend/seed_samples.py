"""Add sample applicants through the API. None of them are real people.

Most rows come from a synthetic Kaggle dataset (sample_data/kaggle_rows.json; source and licence inside).
From each row we keep age, gender, marital status, city tier, state, job, income, existing loans and EMI,
card use, enquiries, late payments, CIBIL score, loan amount, tenure, interest rate and purpose. The dataset
has no names, documents or detailed credit report, so those are made up below by fixed rules (marked
"derived"). A few extra applicants cover groups the dataset lacks: no credit history, farmers, gig workers,
homemakers, a student, a retired person, home, used-vehicle and consumer-durable loans.

Usage: python seed_samples.py [API_BASE]   e.g. http://localhost:8000 or https://<site>/api
"""
import json
import math
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
TODAY = date(2026, 11, 30)

FIRST = {
    "Male": ["Aarav", "Rohit", "Imran", "Sandeep", "Vikram", "Manoj", "Harish", "Anil", "Kiran", "Faizan", "Gurpreet",
             "Suresh", "Arun", "Prakash", "Rakesh", "Deepak", "Sunil", "Joseph", "Nitin", "Ravi", "Ajay", "Mohan",
             "Abhishek", "Sanjay", "Tarun", "Venkat", "Yusuf", "Pradeep", "Gaurav", "Ashok"],
    "Female": ["Priya", "Sneha", "Kavita", "Anjali", "Fatima", "Lakshmi", "Pooja", "Meera", "Harpreet", "Divya",
               "Sunita", "Rekha", "Asha", "Nandini", "Shabana", "Geeta", "Swati", "Roshni", "Jyoti", "Mary"],
    "Other": ["Alex", "Kiran", "Ashwini", "Ravi"],
}
SURNAME = {
    "Andhra Pradesh": ["Reddy", "Naidu"], "Bihar": ["Kumar", "Prasad"], "Delhi": ["Malhotra", "Khanna"],
    "Gujarat": ["Patel", "Shah"], "Haryana": ["Yadav", "Malik"], "Karnataka": ["Gowda", "Hegde"],
    "Kerala": ["Nair", "Thomas"], "Madhya Pradesh": ["Tiwari", "Mishra"], "Maharashtra": ["Patil", "Deshmukh"],
    "Punjab": ["Singh", "Gill"], "Rajasthan": ["Rathore", "Meena"], "Tamil Nadu": ["Iyer", "Murugan"],
    "Telangana": ["Rao", "Goud"], "Uttar Pradesh": ["Verma", "Ansari"], "West Bengal": ["Das", "Banerjee"],
}
EMPLOYMENT = {
    "Salaried - Private": "Salaried - private company", "Salaried - Government": "Salaried - government",
    "Salaried - PSU": "Salaried - government", "Self-Employed Professional": "Self-employed - professional",
    "Business Owner": "Self-employed - business owner",
}
EMPLOYER = {
    "Salaried - Private": ["IT services company", "Pharma distributor", "Retail chain", "Textile mill", "Call centre"],
    "Salaried - Government": ["State revenue department", "Municipal corporation", "Government school"],
    "Salaried - PSU": ["Public sector bank", "Indian Railways", "State power utility"],
    "Self-Employed Professional": ["Chartered accountant practice", "Dental clinic", "Architect", "Tuition centre"],
    "Business Owner": ["Kirana store", "Garment shop", "Mobile accessories shop", "Small restaurant", "Hardware store"],
}
PURPOSE_TEXT = {
    "Wedding": "Wedding expenses", "Medical Emergency": "Hospital bills", "Personal Expense": "Household expenses",
    "Debt Consolidation": "Paying off costlier loans", "Home Renovation": "Repairs and renovation at home",
}


def pick(options, key):
    return options[sum(map(ord, key)) % len(options)]


def num(x, default=0.0):
    return float(x) if x not in ("", None) else default


def pan_for(key, surname):
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    h = sum((i + 1) * ord(c) for i, c in enumerate(key))
    head = "".join(letters[(h // 24 ** i) % 24] for i in range(3))
    return f"{head}P{surname[0]}{h % 9000 + 1000}{letters[h % 24]}"


def loan_for(r, age, emp):
    """Dataset purpose + collateral flag -> our loan type, purpose text and value of the security."""
    purpose, amount, secured = r["loan_purpose"], num(r["loan_amount_requested_inr"]), r["collateral_provided"] == "Yes"
    if purpose == "Vehicle Purchase":
        if amount <= 150000:
            return "Two-wheeler loan", "New scooter", round(amount / 0.85, -3)
        return "Car loan", "Small car for the family", round(amount / 0.8, -3)
    if purpose == "Home Renovation" and secured:
        return "Loan against property", "Renovating the family home", round(amount * 4, -4)
    if purpose == "Education":
        if age < 30:
            return "Education loan", "Postgraduate course", None
        return "Personal loan", "Child's college fees", None
    if purpose == "Business Expansion":
        if emp in ("Business Owner", "Self-Employed Professional"):
            if secured:
                return "Loan against property", "Expanding the business", round(amount * 4, -4)
            return "Business loan", "Stock and equipment", None
        return "Personal loan", "Starting a side business", None
    if secured:  # weddings, medical bills and the like are commonly financed against gold
        return "Gold loan", PURPOSE_TEXT[purpose], round(amount / 0.75, -3)
    return "Personal loan", PURPOSE_TEXT[purpose], None


def from_dataset(r):
    key = r["applicant_id"]
    gender = {"Male": "Man", "Female": "Woman"}.get(r["gender"], "Other")
    state = "Delhi" if r["state"] == "Delhi NCR" else r["state"]
    surname = pick(SURNAME[state], key)
    first = pick(FIRST[r["gender"]], key + "f")
    age = int(r["age"])
    emp = r["employment_type"]
    income = num(r["monthly_income_inr"])
    vintage = num(r["bank_account_vintage_years"], 2.0)
    late = int(num(r["late_payments_last_12m"]))
    emi_now = num(r["existing_emi_monthly_inr"])
    active = int(num(r["existing_loans_count"])) or (1 if emi_now else 0)
    married = r["marital_status"] == "Married"
    loan_type, purpose, asset = loan_for(r, age, emp)
    tenure = int(r["loan_tenure_months"])
    if loan_type == "Gold loan":
        tenure = min(tenure, 36)

    # derived: credit report details the dataset doesn't have
    closed = 1 if age > 30 else 0
    outstanding = round(emi_now * 18, -3)
    sanctioned = round(outstanding * 1.5, -3)
    history = int(min(max(vintage * 12, 12), (age - 18) * 12))

    docs = {"pan", "aadhaar", "bank_statement"}
    if emp.startswith("Salaried"):
        docs |= {"salary_slips"} | ({"form_16"} if emp != "Salaried - Private" or income > 50000 else set())
    elif emp == "Business Owner":
        docs |= {"itr", "gst_or_udyam"} if income >= 25000 else set()
    else:
        docs |= {"itr"}
    if loan_type in ("Two-wheeler loan", "Car loan"):
        docs.add("driving_licence")
    if r["city_tier"] == "Tier 3":
        docs.add("voter_id")
    if income > 150000:
        docs.add("passport")

    co = {}
    if loan_type == "Education loan":
        co = {"has_co_applicant": True, "co_name": f"{pick(FIRST['Male'], key + 'p')} {surname}", "co_relation": "Parent",
              "co_occupation": "Salaried - government", "co_monthly_income": round(income * 1.2, -2),
              "co_existing_emi": 0, "co_bureau_score": 745}
    elif loan_type == "Loan against property" and married:
        co = {"has_co_applicant": True, "co_name": f"{pick(FIRST['Female' if gender == 'Man' else 'Male'], key + 's')} {surname}",
              "co_relation": "Spouse", "co_occupation": "Homemaker" if gender == "Man" else "Salaried - private company",
              "co_monthly_income": 0 if gender == "Man" else round(income * 0.6, -2), "co_existing_emi": 0,
              "co_bureau_score": None}

    return {
        "name_tag": f"{first} {surname}",
        "date_of_birth": (TODAY - timedelta(days=int(age * 365.25) + sum(map(ord, key)) % 300)).isoformat(),
        "state": state, "city_tier": r["city_tier"], "gender": gender, "marital_status": r["marital_status"],
        "dependents": (1 + sum(map(ord, key)) % 3) if married else (sum(map(ord, key)) % 2 if r["marital_status"] != "Single" else 0),
        "homemaker": False, "employment_type": EMPLOYMENT[emp], "employer_or_business": pick(EMPLOYER[emp], key),
        "years_in_work": max(1, min(age - 20, round(vintage))), "monthly_income": income,
        **co,
        "loan_type": loan_type, "loan_purpose": purpose, "loan_amount": num(r["loan_amount_requested_inr"]),
        "asset_value": asset, "tenure_months": tenure, "interest_rate": num(r["interest_rate_offered_pct"]),
        "pan": True, "pan_number": pan_for(key, surname), "aadhaar": True, "aadhaar_last4": f"{sum(map(ord, key)) * 37 % 10000:04d}",
        **{d: d in docs for d in ("voter_id", "driving_licence", "passport", "salary_slips", "form_16", "itr",
                                  "bank_statement", "gst_or_udyam")},
        "bureau_consent": True, "no_credit_history": False, "bureau_score": int(r["cibil_score"]),
        "card_utilisation": num(r["credit_utilization_ratio_pct"]),
        "pri_total_loans": active + closed, "pri_active_loans": active,
        "pri_overdue_loans": 1 if late >= 3 and active else 0,
        "pri_outstanding": outstanding, "pri_sanctioned": sanctioned, "pri_disbursed": round(sanctioned * 0.97, -3),
        "pri_emi": emi_now, "new_loans_6m": 1 if active >= 3 else 0,
        "missed_payment_loans_6m": min(active, math.ceil(late / 2)), "late_30_12m": late,
        "late_90_24m": 1 if late >= 4 else 0, "written_off_settled": 0,
        "avg_loan_age_months": history // 2, "credit_history_months": history,
        "enquiries": int(num(r["num_credit_inquiries_last_6m"])),
    }


def extra(name, dob, gender, state, tier, marital, dependents, work, employer, years, income, loan_type, purpose,
          amount, asset, tenure, rate, docs, pan_number="", aadhaar4="", homemaker=False, report=None, co=None):
    return {"name_tag": name, "date_of_birth": dob, "state": state, "city_tier": tier, "gender": gender,
            "marital_status": marital, "dependents": dependents, "homemaker": homemaker, "employment_type": work,
            "employer_or_business": employer, "years_in_work": years, "monthly_income": income, **(co or {}),
            "loan_type": loan_type, "loan_purpose": purpose, "loan_amount": amount, "asset_value": asset,
            "tenure_months": tenure, "interest_rate": rate, "pan": "pan" in docs, "pan_number": pan_number,
            "aadhaar": "aadhaar" in docs, "aadhaar_last4": aadhaar4,
            **{d: d in docs for d in ("voter_id", "driving_licence", "passport", "salary_slips", "form_16", "itr",
                                      "bank_statement", "gst_or_udyam")},
            "bureau_consent": True, **(report or {"no_credit_history": True, "bureau_score": None})}


def report(score, **fields):
    return {"no_credit_history": False, "bureau_score": score, **fields}


# Groups the dataset doesn't have: no credit history, farmers, gig workers, homemakers, a student, a retired person.
EXTRAS = [
    extra("Ravi Kulkarni", "2000-03-14", "Man", "Maharashtra", "Tier 2", "Single", 0, "Self-employed - business owner",
          "Mobile repair shop", 4, 28000, "Two-wheeler loan", "Scooter for doorstep repairs", 60000, 80000, 24, 12,
          ["pan", "aadhaar", "driving_licence", "bank_statement"], "BQKPK4821L", "4821"),
    extra("Deepak Verma", "2003-08-21", "Man", "Delhi", "Tier 1", "Single", 0, "Gig or daily-wage worker",
          "Food delivery partner", 2, 24000, "Two-wheeler loan", "Bike for delivery work", 72000, 85000, 24, 14,
          ["aadhaar", "driving_licence", "bank_statement"], aadhaar4="6075"),
    extra("Anjali Patil", "1995-01-09", "Woman", "Maharashtra", "Tier 3", "Married", 2, "Homemaker",
          "Home tiffin service", 2, 15000, "Consumer durable loan", "Refrigerator for the tiffin business", 32000,
          38000, 12, 16, ["aadhaar", "voter_id", "bank_statement"], aadhaar4="5512", homemaker=True),
    extra("Fatima Khan", "1974-06-15", "Woman", "Karnataka", "Tier 2", "Widowed", 1, "Homemaker",
          "Embroidery work from home", 6, 18000, "Gold loan", "Son's college fees", 60000, 90000, 12, 10,
          ["aadhaar", "voter_id"], aadhaar4="8841", homemaker=True,
          report=report(690, pri_total_loans=1, pri_active_loans=1, pri_outstanding=22000, pri_sanctioned=35000,
                        pri_disbursed=35000, pri_emi=1900, avg_loan_age_months=14, credit_history_months=14)),
    extra("Suresh Yadav", "1980-09-02", "Man", "Uttar Pradesh", "Tier 3", "Married", 3, "Farmer",
          "Wheat and sugarcane farm", 22, 25000, "Gold loan", "Seeds and fertiliser for the rabi crop", 120000,
          180000, 12, 9.5, ["pan", "aadhaar", "voter_id", "bank_statement"], "EYDPY5547H", "3390",
          report=report(712, pri_total_loans=2, pri_sanctioned=90000, pri_disbursed=90000, avg_loan_age_months=40,
                        credit_history_months=74)),
    extra("Lakshmi Murugan", "1990-04-11", "Woman", "Tamil Nadu", "Tier 3", "Married", 2, "Farmer",
          "Dairy (four cows)", 9, 16000, "Used vehicle loan", "Second-hand pickup for milk delivery", 180000, 260000,
          36, 15, ["aadhaar", "voter_id", "driving_licence", "bank_statement"], aadhaar4="1207"),
    extra("Neha Gupta", "2005-02-17", "Woman", "Madhya Pradesh", "Tier 2", "Single", 0, "Student",
          "B.Tech, final year", 0, 0, "Education loan", "M.Tech fees and hostel", 450000, None, 84, 10.5,
          ["pan", "aadhaar", "itr", "bank_statement"], "CPGPG3381M", "9915",
          co={"has_co_applicant": True, "co_name": "Ramesh Gupta", "co_relation": "Parent",
              "co_occupation": "Self-employed - business owner", "co_monthly_income": 55000, "co_existing_emi": 4000,
              "co_bureau_score": 731}),
    extra("Rahul Mehta", "1984-10-05", "Man", "Madhya Pradesh", "Tier 2", "Married", 2, "Salaried - government",
          "State electricity board", 12, 110000, "Home loan", "2BHK flat in Indore", 2500000, 4000000, 240, 8.6,
          ["pan", "aadhaar", "passport", "salary_slips", "form_16", "itr"], "JKMPM1199A", "2204",
          co={"has_co_applicant": True, "co_name": "Shalini Mehta", "co_relation": "Spouse",
              "co_occupation": "Salaried - private company", "co_monthly_income": 48000, "co_existing_emi": 0,
              "co_bureau_score": 768},
          report=report(781, pri_total_loans=5, pri_active_loans=1, pri_outstanding=140000, pri_sanctioned=900000,
                        pri_disbursed=880000, pri_emi=9200, avg_loan_age_months=44, credit_history_months=118,
                        enquiries=1, card_utilisation=22)),
    extra("Joseph Thomas", "1962-12-01", "Man", "Kerala", "Tier 2", "Married", 0, "Retired", "Pension from the state",
          3, 32000, "Personal loan", "Cataract surgery", 80000, None, 24, 13,
          ["pan", "aadhaar", "bank_statement"], "AFTPT6652K", "4410",
          report=report(802, pri_total_loans=3, pri_sanctioned=400000, pri_disbursed=400000, avg_loan_age_months=96,
                        credit_history_months=210)),
]


def samples():
    data = json.loads((Path(__file__).parent / "sample_data" / "kaggle_rows.json").read_text())
    rows = [dict(zip(data["cols"], r)) for r in data["rows"]]
    out, seen = [], {e["name_tag"] for e in EXTRAS}
    for r in rows:
        a = from_dataset(r)
        while a["name_tag"] in seen:  # keep names unique: try the next first name
            first, surname = a["name_tag"].split(" ", 1)
            pool = FIRST[r["gender"]]
            a["name_tag"] = f"{pool[(pool.index(first) + 1) % len(pool)]} {surname}"
        seen.add(a["name_tag"])
        out.append(a)
    return out + EXTRAS


def post(body):
    req = urllib.request.Request(f"{API}/applicants", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


if __name__ == "__main__":
    for s in samples():
        a = post(s)
        print(f"{a['name_tag']:<20} {s['loan_type']:<22} Traditional {'yes' if a['traditional']['approved'] else 'no ':<4}"
              f"CreditSaathi {a['creditsaathi']['score']} {'yes' if a['creditsaathi']['approved'] else 'no'}")
