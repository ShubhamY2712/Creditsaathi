"""Add sample applicants through the API. None of them are real people.

Most rows come from a synthetic Kaggle dataset (sample_data/kaggle_rows.json; source and licence inside).
From each row we keep age, gender, marital status, city tier, state, job, income, existing loans and EMI,
card use, enquiries, late payments, CIBIL score, loan amount, tenure and purpose. The dataset has no names,
documents, collateral values or detailed credit report, so those are made up below by fixed rules (marked
"derived"). The interest rate is not sent: the API prices it from the loan type, collateral and CIBIL score. A few extra applicants cover groups the dataset lacks: no credit history, farmers, gig workers,
homemakers, a student, a retired person, home, used-vehicle and consumer-durable loans, and first-time
borrowers with no credit report (the group CreditSaathi is built for).

Usage: python seed_samples.py [API_BASE]   e.g. http://localhost:8000 or https://<site>/api
"""
import json
import math
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from app.application import EMPLOYMENT as GROUP, LOAN_TYPES, max_ltv, max_tenure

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


def covered(collateral, amount, share):
    """derived: a collateral value that puts the loan at `share` of the lender's LTV cap."""
    return round(amount / (max_ltv(collateral, amount) / 100 * share), -3)


def loan_for(r, age, emp, key):
    """Dataset purpose + collateral flag -> loan type, purpose text, collateral and its value."""
    purpose, amount, secured = r["loan_purpose"], num(r["loan_amount_requested_inr"]), r["collateral_provided"] == "Yes"
    if purpose == "Vehicle Purchase":
        if amount <= 150000:
            return "Two-wheeler loan", "New scooter", "vehicle_2w", round(amount / 0.85, -3)
        return "Car loan", "Small car for the family", "vehicle_car", round(amount / 0.8, -3)
    if purpose == "Home Renovation" and secured:
        return "Loan against property", "Renovating the family home", "property_res", round(amount * 4, -4)
    if purpose == "Education" and age < 30:
        if amount > LOAN_TYPES["Education loan"]["collateral_free_up_to"]:
            return "Education loan", "Postgraduate course", "property_res", round(amount * 3, -4)
        return "Education loan", "Postgraduate course", "none", None
    if purpose == "Business Expansion" and emp in ("Business Owner", "Self-Employed Professional"):
        if secured:
            return "Loan against property", "Expanding the business", "property_com", round(amount * 3, -4)
        return "Business loan", "Stock and equipment", "none", None
    text = {"Education": "Child's college fees", "Business Expansion": "Starting a side business"}.get(purpose) \
        or PURPOSE_TEXT[purpose]
    if secured:  # weddings, medical bills and the like are commonly financed against gold
        return "Gold loan", text, "gold", covered("gold", amount, 0.9)
    # derived: personal loans here are always secured. Salaried people pledge an FD or an insurance policy,
    # the self-employed gold or investments, larger amounts a house.
    if amount > 1_000_000:
        coll = "property_res"
    elif emp.startswith("Salaried"):
        coll = pick(["fd", "insurance"], key)
    else:
        coll = pick(["gold", "securities"], key)
    return "Personal loan", text, coll, covered(coll, amount, pick([0.7, 0.85, 0.95], key + "c"))


def fit_tenure(loan_type, occupation, dob, wanted, collateral):
    """Tenure the applicant asked for, cut to what the product and their age allow."""
    age = (TODAY - date.fromisoformat(dob)).days / 365.25
    lo = LOAN_TYPES[loan_type]["tenure"][0]
    hi = max_tenure(loan_type, GROUP[occupation], occupation, age, collateral)
    return max(lo, min(hi, wanted))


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
    loan_type, purpose, collateral, asset = loan_for(r, age, emp, key)
    dob = (TODAY - timedelta(days=int(age * 365.25) + sum(map(ord, key)) % 300)).isoformat()
    tenure = fit_tenure(loan_type, EMPLOYMENT[emp], dob, int(r["loan_tenure_months"]), collateral)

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

    co, edu, biz = {}, {}, {}
    amount = num(r["loan_amount_requested_inr"])
    if loan_type == "Education loan":
        # derived: a salaried parent with a clean, ordinary credit report
        co_income = round(income * 1.2, -2)
        co = {"has_co_applicant": True, "co_name": f"{pick(FIRST['Male'], key + 'p')} {surname}", "co_relation": "Parent",
              "co_occupation": "Salaried - government", "co_monthly_income": co_income, "co_existing_emi": 0,
              "co_bureau_score": 745, "co_pan": True, "co_aadhaar": True, "co_total_loans": 3, "co_active_loans": 0,
              "co_sanctioned": round(co_income * 8, -4), "co_disbursed": round(co_income * 8, -4),
              "co_credit_history_months": 132, "co_avg_loan_age_months": 50, "co_enquiries": 1}
        edu = {"edu_course": "MBA", "edu_institute": pick(["Symbiosis Institute, Pune", "IMT Nagpur", "Christ University"], key),
               "edu_location": "India", "edu_course_months": 24, "edu_admission_letter": True,
               "edu_total_cost": round(amount / 0.95 if amount > 400000 else amount * 1.1, -3) + 1000}
    elif loan_type == "Loan against property" and married:
        # derived: the spouse co-owns the house and has no credit history of their own
        co = {"has_co_applicant": True, "co_name": f"{pick(FIRST['Female' if gender == 'Man' else 'Male'], key + 's')} {surname}",
              "co_relation": "Spouse", "co_occupation": "Homemaker" if gender == "Man" else "Salaried - private company",
              "co_monthly_income": 0 if gender == "Man" else round(income * 0.6, -2), "co_existing_emi": 0,
              "co_bureau_score": None, "co_pan": gender != "Man", "co_aadhaar": True, "co_no_credit_history": True}
    if emp in ("Business Owner", "Self-Employed Professional"):
        # derived: turnover from income at a 15% (shop) or 50% (professional) margin; GST registration above the
        # Rs 40 lakh / Rs 20 lakh thresholds; bounces and GST gaps follow the late payments in the dataset.
        turnover = round(income * 12 / (0.15 if emp == "Business Owner" else 0.5), -4)
        gst = turnover > (4_000_000 if emp == "Business Owner" else 2_000_000)
        biz = {"biz_turnover": turnover, "biz_gst_registered": gst, "biz_gst_months_filed": (12 if late < 3 else 9) if gst else 0,
               "biz_avg_balance": round(income * 0.6, -3), "biz_bounces_6m": late // 2}

    return {
        "name_tag": f"{first} {surname}",
        "date_of_birth": dob,
        "state": state, "city_tier": r["city_tier"], "gender": gender, "marital_status": r["marital_status"],
        "dependents": (1 + sum(map(ord, key)) % 3) if married else (sum(map(ord, key)) % 2 if r["marital_status"] != "Single" else 0),
        "homemaker": False, "employment_type": EMPLOYMENT[emp], "employer_or_business": pick(EMPLOYER[emp], key),
        "years_in_work": max(1, min(age - 20, round(vintage))), "monthly_income": income,
        **co, **biz,
        "loan_type": loan_type, "loan_purpose": purpose, "loan_amount": num(r["loan_amount_requested_inr"]),
        "collateral_type": collateral, "asset_value": asset, "tenure_months": tenure, **edu,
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
          amount, collateral, asset, tenure, docs, pan_number="", aadhaar4="", homemaker=False, report=None, co=None,
          more=None):
    return {"name_tag": name, "date_of_birth": dob, "state": state, "city_tier": tier, "gender": gender,
            "marital_status": marital, "dependents": dependents, "homemaker": homemaker, "employment_type": work,
            "employer_or_business": employer, "years_in_work": years, "monthly_income": income, **(co or {}),
            "loan_type": loan_type, "loan_purpose": purpose, "loan_amount": amount, "collateral_type": collateral,
            "asset_value": asset, "tenure_months": fit_tenure(loan_type, work, dob, tenure, collateral),
            "pan": "pan" in docs, "pan_number": pan_number,
            "aadhaar": "aadhaar" in docs, "aadhaar_last4": aadhaar4,
            **{d: d in docs for d in ("voter_id", "driving_licence", "passport", "salary_slips", "form_16", "itr",
                                      "bank_statement", "gst_or_udyam", "rent_agreement", "pension_order",
                                      "land_record", "kcc_passbook", "payout_statement")},
            "bureau_consent": True, **(report or {"no_credit_history": True, "bureau_score": None}), **(more or {})}


def report(score, **fields):
    return {"no_credit_history": False, "bureau_score": score, **fields}


# Groups the dataset doesn't have: no credit history, farmers, gig workers, homemakers, a student, a retired person.
EXTRAS = [
    extra("Ravi Kulkarni", "2000-03-14", "Man", "Maharashtra", "Tier 2", "Single", 0, "Self-employed - business owner",
          "Mobile repair shop", 4, 28000, "Two-wheeler loan", "Scooter for doorstep repairs", 60000, "vehicle_2w", 80000, 24,
          ["pan", "aadhaar", "driving_licence", "bank_statement"], "BQKPK4821L", "4821",
          more={"biz_turnover": 900000, "biz_avg_balance": 15000, "biz_bounces_6m": 0}),
    extra("Deepak Verma", "2003-08-21", "Man", "Delhi", "Tier 1", "Single", 0, "Gig or daily-wage worker",
          "Food delivery partner", 2, 24000, "Two-wheeler loan", "Bike for delivery work", 72000, "vehicle_2w", 85000, 24,
          ["aadhaar", "driving_licence", "bank_statement", "payout_statement"], aadhaar4="6075"),
    extra("Anjali Patil", "1995-01-09", "Woman", "Maharashtra", "Tier 3", "Married", 2, "Homemaker",
          "Home tiffin service", 2, 15000, "Consumer durable loan", "Refrigerator for the tiffin business", 32000,
          "product", 38000, 12, ["aadhaar", "voter_id", "bank_statement"], aadhaar4="5512", homemaker=True,
          more={"home_income_source": "Home-based business (tiffin, tailoring, beauty, crafts)", "income_received_via": "UPI"}),
    extra("Fatima Khan", "1974-06-15", "Woman", "Karnataka", "Tier 2", "Widowed", 1, "Homemaker",
          "Embroidery work from home", 6, 18000, "Gold loan", "Son's college fees", 60000, "gold", 90000, 12,
          ["aadhaar", "voter_id"], aadhaar4="8841", homemaker=True,
          more={"home_income_source": "Home-based business (tiffin, tailoring, beauty, crafts)", "income_received_via": "Cash"},
          report=report(690, pri_total_loans=1, pri_active_loans=1, pri_outstanding=22000, pri_sanctioned=35000,
                        pri_disbursed=35000, pri_emi=1900, avg_loan_age_months=14, credit_history_months=14)),
    extra("Suresh Yadav", "1980-09-02", "Man", "Uttar Pradesh", "Tier 3", "Married", 3, "Farmer",
          "Wheat and sugarcane farm", 22, 25000, "Gold loan", "Seeds and fertiliser for the rabi crop", 120000,
          "gold", 180000, 12, ["pan", "aadhaar", "voter_id", "bank_statement", "land_record", "kcc_passbook"],
          "EYDPY5547H", "3390",
          more={"farm_land_acres": 4.5, "farm_land_ownership": "Owned", "farm_activity": "Wheat and sugarcane", "has_kcc": True},
          report=report(712, pri_total_loans=2, pri_sanctioned=90000, pri_disbursed=90000, avg_loan_age_months=40,
                        credit_history_months=74)),
    extra("Lakshmi Murugan", "1990-04-11", "Woman", "Tamil Nadu", "Tier 3", "Married", 2, "Farmer",
          "Dairy (four cows)", 9, 16000, "Used vehicle loan", "Second-hand pickup for milk delivery", 180000, "vehicle_used",
          260000, 36, ["aadhaar", "voter_id", "driving_licence", "bank_statement"], aadhaar4="1207",
          more={"farm_land_acres": 0.5, "farm_land_ownership": "Owned", "farm_activity": "Dairy, four cows"}),
    extra("Neha Gupta", "2005-02-17", "Woman", "Madhya Pradesh", "Tier 2", "Single", 0, "Student",
          "B.Tech, final year", 0, 0, "Education loan", "M.Tech fees and hostel", 450000, "none", None, 84,
          ["pan", "aadhaar", "itr", "bank_statement"], "CPGPG3381M", "9915",
          co={"has_co_applicant": True, "co_name": "Ramesh Gupta", "co_relation": "Parent",
              "co_occupation": "Self-employed - business owner", "co_monthly_income": 55000, "co_existing_emi": 4000,
              "co_bureau_score": 731, "co_pan": True, "co_aadhaar": True, "co_total_loans": 3, "co_active_loans": 1,
              "co_outstanding": 120000, "co_sanctioned": 500000, "co_disbursed": 490000, "co_credit_history_months": 150,
              "co_avg_loan_age_months": 60, "co_enquiries": 1},
          more={"edu_course": "M.Tech", "edu_institute": "MANIT Bhopal", "edu_location": "India", "edu_course_months": 24,
                "edu_total_cost": 500000, "edu_admission_letter": True}),
    extra("Rahul Mehta", "1984-10-05", "Man", "Madhya Pradesh", "Tier 2", "Married", 2, "Salaried - government",
          "State electricity board", 12, 110000, "Home loan", "2BHK flat in Indore", 2500000, "home", 4000000, 240,
          ["pan", "aadhaar", "passport", "salary_slips", "form_16", "itr"], "JKMPM1199A", "2204",
          co={"has_co_applicant": True, "co_name": "Shalini Mehta", "co_relation": "Spouse",
              "co_occupation": "Salaried - private company", "co_monthly_income": 48000, "co_existing_emi": 0,
              "co_bureau_score": 768, "co_pan": True, "co_aadhaar": True, "co_total_loans": 2, "co_sanctioned": 300000,
              "co_disbursed": 300000, "co_credit_history_months": 96, "co_avg_loan_age_months": 40},
          report=report(781, pri_total_loans=5, pri_active_loans=1, pri_outstanding=140000, pri_sanctioned=900000,
                        pri_disbursed=880000, pri_emi=9200, avg_loan_age_months=44, credit_history_months=118,
                        enquiries=1, card_utilisation=22)),
    extra("Joseph Thomas", "1962-12-01", "Man", "Kerala", "Tier 2", "Married", 0, "Retired", "Pension from the state",
          3, 32000, "Personal loan", "Cataract surgery", 80000, "fd", 120000, 24,
          ["pan", "aadhaar", "bank_statement"], "AFTPT6652K", "4410",
          report=report(802, pri_total_loans=3, pri_sanctioned=400000, pri_disbursed=400000, avg_loan_age_months=96,
                        credit_history_months=210)),
    # First-time borrowers with no credit report: the people CreditSaathi is meant for.
    extra("Sunita Devi", "1992-05-20", "Woman", "Bihar", "Tier 3", "Married", 2, "Gig or daily-wage worker",
          "Domestic worker, three households", 6, 12000, "Gold loan", "Daughter's school admission", 40000, "gold",
          60000, 12, ["aadhaar", "voter_id", "bank_statement"], aadhaar4="7731"),
    extra("Mohan Lal Meena", "1981-07-03", "Man", "Rajasthan", "Tier 3", "Married", 3, "Farmer", "Mustard and bajra farm",
          20, 20000, "Gold loan", "Tube-well repair", 100000, "gold", 150000, 12,
          ["pan", "aadhaar", "voter_id", "bank_statement", "land_record"], "BMLPM2290Q", "5064",
          more={"farm_land_acres": 3, "farm_land_ownership": "Owned and leased", "farm_activity": "Mustard and bajra"}),
    extra("Pooja Sharma", "2003-01-11", "Woman", "Uttar Pradesh", "Tier 2", "Single", 0, "Salaried - private company",
          "Retail chain, store associate", 1, 18000, "Two-wheeler loan", "Scooter to get to work", 65000, "vehicle_2w",
          80000, 36, ["aadhaar", "salary_slips", "bank_statement"], aadhaar4="3318"),
    extra("Arjun Nair", "1999-09-27", "Man", "Kerala", "Tier 2", "Single", 1, "Gig or daily-wage worker",
          "App-based cab driver", 3, 35000, "Used vehicle loan", "Own car instead of a rented one", 300000,
          "vehicle_used", 420000, 48, ["aadhaar", "driving_licence", "bank_statement", "payout_statement"], aadhaar4="9902"),
    extra("Kavita Jadhav", "1988-03-08", "Woman", "Maharashtra", "Tier 3", "Married", 2, "Homemaker",
          "Tailoring from home", 5, 10000, "Consumer durable loan", "Electric sewing machine", 25000, "product", 30000,
          12, ["aadhaar", "voter_id", "bank_statement"], aadhaar4="4127", homemaker=True,
          more={"home_income_source": "Home-based business (tiffin, tailoring, beauty, crafts)", "income_received_via": "UPI"}),
    extra("Imran Shaikh", "1997-12-02", "Man", "Gujarat", "Tier 2", "Married", 1, "Self-employed - business owner",
          "Tea stall near the bus depot", 5, 22000, "Gold loan", "Second stall and a new counter", 80000, "gold",
          110000, 12, ["pan", "aadhaar", "bank_statement", "gst_or_udyam"], "DISPS7710C", "2289",
          more={"biz_turnover": 720000, "biz_avg_balance": 9000, "biz_bounces_6m": 0}),
    extra("Harpreet Kaur", "1995-06-14", "Woman", "Punjab", "Tier 2", "Single", 0, "Self-employed - professional",
          "Beauty parlour", 4, 30000, "Personal loan", "New salon chairs and equipment", 150000, "fd", 200000, 24,
          ["pan", "aadhaar", "itr", "bank_statement"], "CHKPK3302R", "6610",
          more={"biz_turnover": 1000000, "biz_avg_balance": 25000, "biz_bounces_6m": 0}),
    extra("Ganesh Gowda", "1976-02-25", "Man", "Karnataka", "Tier 3", "Married", 2, "Farmer", "Areca nut plantation",
          25, 18000, "Two-wheeler loan", "Motorcycle for the farm", 70000, "vehicle_2w", 85000, 24,
          ["aadhaar", "voter_id", "driving_licence", "bank_statement", "land_record"], aadhaar4="8395",
          more={"farm_land_acres": 2, "farm_land_ownership": "Owned", "farm_activity": "Areca nut plantation"}),
    # Guarantors: required for a first home loan with no credit history; optional support for a borderline applicant.
    extra("Rohan Joshi", "1999-07-19", "Man", "Maharashtra", "Tier 1", "Single", 0, "Salaried - private company",
          "Software company, junior engineer", 3, 85000, "Home loan", "1BHK flat in Pune", 2500000, "home", 3200000, 240,
          ["pan", "aadhaar", "salary_slips", "form_16", "bank_statement"], "AJRPJ5521K", "6718",
          more={"has_guarantor": True, "g_name": "Sudhir Joshi", "g_relation": "Other relative",
                "g_occupation": "Salaried - government", "g_monthly_income": 140000, "g_existing_emi": 12000,
                "g_bureau_score": 801, "g_pan": True, "g_aadhaar": True, "g_total_loans": 5, "g_active_loans": 1,
                "g_outstanding": 380000, "g_sanctioned": 2600000, "g_disbursed": 2550000,
                "g_credit_history_months": 210, "g_avg_loan_age_months": 84, "g_enquiries": 0}),
    extra("Meenakshi Iyer", "1981-11-03", "Woman", "Tamil Nadu", "Tier 1", "Divorced", 1, "Self-employed - professional",
          "Physiotherapy clinic", 9, 70000, "Loan against property", "New clinic equipment", 800000, "property_res",
          2500000, 84, ["pan", "aadhaar", "itr", "bank_statement"], "BMIPI8830D", "1452",
          report=report(668, pri_total_loans=4, pri_active_loans=2, pri_outstanding=210000, pri_sanctioned=900000,
                        pri_disbursed=880000, pri_emi=9800, missed_payment_loans_6m=1, late_30_12m=1,
                        avg_loan_age_months=30, credit_history_months=96, enquiries=2, card_utilisation=64),
          more={"biz_turnover": 1700000, "biz_avg_balance": 48000, "biz_bounces_6m": 1,
                "has_guarantor": True, "g_name": "Karthik Iyer", "g_relation": "Sibling",
                "g_occupation": "Salaried - private company", "g_monthly_income": 160000, "g_existing_emi": 22000,
                "g_bureau_score": 784, "g_pan": True, "g_aadhaar": True, "g_total_loans": 3, "g_active_loans": 1,
                "g_outstanding": 900000, "g_sanctioned": 3000000, "g_disbursed": 3000000,
                "g_credit_history_months": 150, "g_avg_loan_age_months": 60, "g_enquiries": 1}),
    # A homemaker whose income is rent
    extra("Savita Kulkarni", "1968-08-30", "Woman", "Karnataka", "Tier 2", "Widowed", 0, "Homemaker",
          "Rents out two rooms", 10, 14000, "Gold loan", "Roof repair", 70000, "gold", 100000, 12,
          ["pan", "aadhaar", "bank_statement", "rent_agreement"], "CSKPK7731B", "3046", homemaker=True,
          more={"home_income_source": "Rent from property", "income_received_via": "Bank transfer"}),
]



# ---- Scenario set: one applicant per situation the app handles that the rows above don't already cover ----
def _age_dob(name, age):
    return (TODAY - timedelta(days=int(age * 365.25) + sum(map(ord, name)) % 150)).isoformat()


def rep(score, total=3, active=1, emi=4000, sanc=None, hist=72, avg=30, enq=1, late30=0, late90=0, wo=0, missed=0,
        overdue=0, util=None, new=0):
    """A credit report summary (made up)."""
    return report(score, pri_total_loans=total, pri_active_loans=active, pri_overdue_loans=overdue,
                  pri_outstanding=emi * 18, pri_sanctioned=sanc or emi * 40, pri_disbursed=sanc or emi * 40,
                  pri_emi=emi, enquiries=enq, late_30_12m=late30, late_90_24m=late90, written_off_settled=wo,
                  missed_payment_loans_6m=missed, new_loans_6m=new, credit_history_months=hist,
                  avg_loan_age_months=avg, card_utilisation=util, amount_overdue=overdue * 6000)


def person(p, name, rel, occ, income, emi=0, score=None, none=False, total=3, active=1, sanc=400000, hist=96,
           avg=40, enq=1, late30=0, pan=True):
    """A co-applicant (p="co_") or guarantor (p="g_") with their own KYC and credit report."""
    flag = "has_co_applicant" if p == "co_" else "has_guarantor"
    d = {flag: True, p + "name": name, p + "relation": rel, p + "occupation": occ, p + "monthly_income": income,
         p + "existing_emi": emi, p + "pan": pan, p + "aadhaar": True, p + "no_credit_history": none,
         p + "bureau_score": None if none else score}
    if not none:
        d.update({p + "total_loans": total, p + "active_loans": active, p + "outstanding": emi * 18,
                  p + "sanctioned": sanc, p + "disbursed": sanc, p + "credit_history_months": hist,
                  p + "avg_loan_age_months": avg, p + "enquiries": enq, p + "late_30_12m": late30})
    return d


def biz(turnover, balance, bounces=0, gst_months=None):
    return {"biz_turnover": turnover, "biz_avg_balance": balance, "biz_bounces_6m": bounces,
            "biz_gst_registered": gst_months is not None, "biz_gst_months_filed": gst_months or 0}


def S(name, age, gender, state, tier, marital, deps, occ, employer, years, income, loan_type, purpose, amount,
      coll, asset, tenure, docs, r=None, co=None, g=None, more=None):
    surname = name.split()[-1]
    return extra(name, _age_dob(name, age), gender, state, tier, marital, deps, occ, employer, years, income,
                 loan_type, purpose, amount, coll, asset, tenure, docs,
                 pan_number=pan_for(name, surname) if "pan" in docs else "",
                 aadhaar4=f"{sum(map(ord, name)) * 53 % 10000:04d}" if "aadhaar" in docs else "",
                 homemaker=occ == "Homemaker", report=r, co={**(co or {}), **(g or {})}, more=more)


SAL = ["pan", "aadhaar", "salary_slips", "form_16", "bank_statement"]
BIZ = ["pan", "aadhaar", "itr", "bank_statement", "gst_or_udyam"]
HB = "Home-based business (tiffin, tailoring, beauty, crafts)"

SCENARIOS = [
    # Home loans in each RBI LTV slab, and loans against property (residential and commercial)
    S("Arvind Menon", 34, "Man", "Kerala", "Tier 1", "Married", 2, "Salaried - private company", "Private bank, branch officer",
      8, 95000, "Car loan", "Family car", 800000, "vehicle_car", 950000, 60, SAL + ["itr", "driving_licence"],
      rep(792, total=4, emi=6000, hist=110, util=18)),
    S("Kavya Reddy", 29, "Woman", "Telangana", "Tier 1", "Single", 0, "Salaried - private company", "IT services company",
      5, 110000, "Home loan", "2BHK flat in Hyderabad", 2600000, "home", 2900000, 300, SAL + ["itr"], rep(768, util=25)),
    S("Suresh Bhatia", 41, "Man", "Delhi", "Tier 1", "Married", 2, "Salaried - government", "Central government office",
      15, 140000, "Home loan", "3BHK flat in Dwarka", 5500000, "home", 7200000, 216, SAL + ["itr"], rep(735, emi=9000)),
    S("Rajesh Agarwal", 46, "Man", "Rajasthan", "Tier 1", "Married", 3, "Self-employed - business owner", "Textile trading firm",
      18, 260000, "Home loan", "Independent house in Jaipur", 9000000, "home", 13000000, 216, BIZ,
      rep(805, total=6, active=2, emi=30000, hist=150), more=biz(21000000, 600000, 0, 12)),
    S("Meena Kumari", 48, "Woman", "Bihar", "Tier 2", "Married", 2, "Salaried - government", "Government school teacher",
      20, 62000, "Loan against property", "Daughter's wedding", 1500000, "property_res", 4000000, 120, SAL, rep(718)),
    S("Farhan Qureshi", 39, "Man", "Uttar Pradesh", "Tier 2", "Married", 2, "Self-employed - business owner", "Wholesale grocery",
      12, 120000, "Loan against property", "Second godown", 2000000, "property_com", 4500000, 120, BIZ,
      rep(745, emi=8000), more=biz(9600000, 150000, 0, 12)),
    # Gold loans in each RBI LTV tier
    S("Ramu Naik", 52, "Man", "Odisha", "Tier 3", "Married", 3, "Farmer", "", 25, 18000, "Gold loan", "Kharif sowing",
      200000, "gold", 280000, 12, ["aadhaar", "voter_id", "land_record", "kcc_passbook", "bank_statement"],
      more={"farm_land_acres": 3, "farm_land_ownership": "Owned", "farm_activity": "Paddy", "has_kcc": True}),
    S("Sanjay Kapoor", 44, "Man", "Punjab", "Tier 2", "Married", 2, "Self-employed - business owner", "Auto parts shop",
      10, 90000, "Gold loan", "Stock for the festive season", 400000, "gold", 560000, 12, BIZ,
      rep(688, late30=1, util=55), more=biz(7200000, 60000, 0, 11)),
    S("Anita Shenoy", 50, "Woman", "Karnataka", "Tier 1", "Married", 1, "Self-employed - professional", "Dental clinic",
      20, 180000, "Gold loan", "Clinic equipment", 600000, "gold", 850000, 24, BIZ, rep(762, emi=7000),
      more=biz(4320000, 220000, 0, 12)),
    # Consumer durable, used vehicle, two-wheeler and car at the LTV caps
    S("Rohit Sawant", 23, "Man", "Maharashtra", "Tier 2", "Single", 0, "Salaried - private company", "Retail store supervisor",
      2, 22000, "Consumer durable loan", "Laptop for an evening course", 40000, "product", 45000, 12,
      ["pan", "aadhaar", "salary_slips", "bank_statement"]),
    S("Imtiaz Ansari", 31, "Man", "Uttar Pradesh", "Tier 1", "Married", 2, "Gig or daily-wage worker", "App-based cab driver",
      4, 38000, "Used vehicle loan", "Own cab instead of a rented one", 350000, "vehicle_used", 480000, 48,
      ["pan", "aadhaar", "driving_licence", "bank_statement", "payout_statement"], rep(681, util=40, enq=3)),
    S("Geeta Bhosale", 26, "Woman", "Maharashtra", "Tier 3", "Married", 1, "Salaried - private company", "Garment factory",
      3, 18000, "Two-wheeler loan", "Scooter to reach the factory", 76000, "vehicle_2w", 80000, 36, SAL,
      rep(705, total=1, emi=1500, hist=24, avg=24)),
    S("Sameer Kulkarni", 32, "Man", "Karnataka", "Tier 1", "Married", 1, "Salaried - private company", "Automobile engineer",
      8, 120000, "Car loan", "First car", 1000000, "vehicle_car", 1000000, 84, SAL + ["driving_licence"], rep(785)),
    # Personal loans on each kind of security
    S("Gopal Krishnan", 71, "Man", "Tamil Nadu", "Tier 2", "Married", 0, "Retired", "Retired railway employee", 0, 42000,
      "Personal loan", "Knee surgery", 150000, "insurance", 200000, 36, ["pan", "aadhaar", "pension_order", "bank_statement"],
      rep(810, total=3, active=0, emi=0, sanc=500000, hist=240, avg=96, enq=0)),
    S("Nikhil Joshi", 36, "Man", "Maharashtra", "Tier 1", "Married", 1, "Self-employed - professional", "Chartered accountant practice",
      9, 150000, "Personal loan", "Office renovation", 300000, "securities", 800000, 36, BIZ, rep(745, emi=6000),
      more=biz(3600000, 180000, 0, 12)),
    S("Lata Pawar", 54, "Woman", "Maharashtra", "Tier 3", "Widowed", 1, "Salaried - government", "Zilla parishad clerk", 25,
      48000, "Personal loan", "House repair", 1200000, "property_res", 3000000, 60, SAL, rep(700, late30=1, util=35)),
    S("Varun Saxena", 31, "Man", "Uttar Pradesh", "Tier 1", "Single", 0, "Salaried - private company", "Software tester", 5,
      65000, "Personal loan", "Sister's wedding", 300000, "fd", 350000, 36, SAL, rep(701, util=85, enq=2)),
    # Education loans: abroad with property, small loan in India, no admission letter, scholarship
    S("Aditi Sharma", 22, "Woman", "Delhi", "Tier 1", "Single", 0, "Student", "Recent B.Tech graduate", 0, 0, "Education loan",
      "MS in Computer Science", 2500000, "property_res", 6000000, 120, ["pan", "aadhaar", "passport", "itr", "bank_statement", "salary_slips"],
      co=person("co_", "Rakesh Sharma", "Parent", "Salaried - government", 180000, emi=15000, score=801, total=5, sanc=2500000, hist=200),
      more={"edu_course": "MS Computer Science", "edu_institute": "Technical university in Germany", "edu_location": "Abroad",
            "edu_course_months": 24, "edu_total_cost": 3000000, "edu_admission_letter": True}),
    S("Pooja Yadav", 19, "Woman", "Uttar Pradesh", "Tier 3", "Single", 0, "Student", "Nursing college", 0, 0, "Education loan",
      "B.Sc Nursing fees", 350000, "none", None, 120, ["aadhaar", "land_record", "bank_statement"],
      co=person("co_", "Ram Prakash Yadav", "Parent", "Farmer", 15000, none=True, pan=False),
      more={"edu_course": "B.Sc Nursing", "edu_institute": "Government nursing college, Lucknow", "edu_location": "India",
            "edu_course_months": 48, "edu_total_cost": 360000, "edu_admission_letter": True}),
    S("Karan Malhotra", 21, "Man", "Punjab", "Tier 2", "Single", 0, "Student", "Final-year B.Com", 0, 0, "Education loan",
      "MBA fees", 600000, "none", None, 96, ["pan", "aadhaar", "itr", "bank_statement"],
      co=person("co_", "Vijay Malhotra", "Parent", "Self-employed - business owner", 90000, emi=10000, score=760),
      more={"edu_course": "MBA", "edu_institute": "Private business school, Pune", "edu_location": "India",
            "edu_course_months": 24, "edu_total_cost": 700000, "edu_admission_letter": False}),
    S("Sneha Iyer", 20, "Woman", "Tamil Nadu", "Tier 1", "Single", 0, "Student", "Architecture student", 0, 0, "Education loan",
      "B.Arch fees", 500000, "none", None, 84, ["pan", "aadhaar", "salary_slips", "form_16", "bank_statement"],
      co=person("co_", "Lakshmi Iyer", "Parent", "Salaried - private company", 85000, emi=5000, score=778),
      more={"edu_course": "B.Arch", "edu_institute": "Anna University", "edu_location": "India", "edu_course_months": 60,
            "edu_total_cost": 800000, "edu_scholarship": 250000, "edu_admission_letter": True}),
    # Business loans: young business without ITR, machinery, commercial property
    S("Vivek Rana", 27, "Man", "Haryana", "Tier 2", "Single", 0, "Self-employed - business owner", "Mobile accessories shop",
      1, 40000, "Business loan", "Opening stock", 300000, "none", None, 36, ["pan", "aadhaar", "bank_statement", "gst_or_udyam"],
      rep(742, total=1, emi=3000, hist=30, avg=20), more=biz(3200000, 30000, 0)),
    S("Harish Patel", 45, "Man", "Gujarat", "Tier 2", "Married", 2, "Self-employed - business owner", "Plastic moulding unit",
      14, 160000, "Business loan", "New moulding machine", 1500000, "machinery", 2400000, 60, BIZ, rep(781, emi=12000),
      more=biz(12800000, 250000, 0, 12)),
    S("Naveen Rao", 38, "Man", "Andhra Pradesh", "Tier 2", "Married", 2, "Self-employed - business owner", "Hardware store",
      8, 110000, "Business loan", "Second outlet", 2000000, "property_com", 4200000, 84, BIZ, rep(722, late30=1, emi=8000),
      more=biz(8800000, 140000, 0, 12)),
    # Cash-flow checks that fail: GST gaps, low balance, a young business
    S("Asif Khan", 33, "Man", "Madhya Pradesh", "Tier 2", "Married", 1, "Self-employed - business owner", "Electronics repair",
      6, 55000, "Personal loan", "Workshop tools", 200000, "gold", 260000, 24, BIZ,
      rep(722, missed=1, late30=1, enq=2), more=biz(4400000, 40000, 0, 8)),
    S("Deepa Nair", 37, "Woman", "Kerala", "Tier 2", "Divorced", 1, "Self-employed - professional", "Yoga studio", 5, 50000,
      "Personal loan", "Studio flooring", 250000, "fd", 300000, 36, BIZ, rep(728, enq=3, util=60), more=biz(1200000, 3000, 0)),
    # Declines on bank checks
    S("Manish Gupta", 35, "Man", "Maharashtra", "Tier 1", "Married", 2, "Salaried - private company", "Logistics firm", 7, 60000,
      "Car loan", "Bigger car", 900000, "vehicle_car", 1000000, 60, SAL, rep(770, total=5, active=3, emi=22000)),
    S("Rakesh Tiwari", 42, "Man", "Madhya Pradesh", "Tier 2", "Married", 3, "Salaried - private company", "Pharma sales",
      12, 58000, "Two-wheeler loan", "Bike for field visits", 90000, "vehicle_2w", 105000, 36, SAL, rep(728, total=5, wo=1)),
    S("Sunil Chauhan", 40, "Man", "Himachal Pradesh", "Tier 3", "Married", 2, "Self-employed - business owner", "Small hotel",
      9, 75000, "Gold loan", "Repairs before the tourist season", 150000, "gold", 210000, 12, BIZ,
      rep(712, late90=1, late30=1, missed=1), more=biz(6000000, 90000, 0, 12)),
    S("Pratibha Singh", 30, "Woman", "Jharkhand", "Tier 2", "Married", 1, "Salaried - government", "Railway clerk", 6, 52000,
      "Two-wheeler loan", "Scooter", 80000, "vehicle_2w", 95000, 36, SAL, rep(716, late30=2, missed=1)),
    S("Bhola Paswan", 47, "Man", "Bihar", "Tier 3", "Married", 4, "Gig or daily-wage worker", "Construction labourer", 15, 14000,
      "Gold loan", "Hospital bills", 50000, "gold", 75000, 12, ["aadhaar", "voter_id"]),
    # Guarantors: a required one who can't carry the loan, an optional one
    S("Ajay Thakur", 26, "Man", "Himachal Pradesh", "Tier 2", "Single", 0, "Salaried - private company", "Hotel front office",
      3, 32000, "Home loan", "1BHK in Shimla", 1200000, "home", 1400000, 300, SAL,
      g=person("g_", "Om Prakash Thakur", "Other relative", "Salaried - private company", 25000, emi=8000, score=702)),
    S("Simran Kaur", 24, "Woman", "Punjab", "Tier 1", "Single", 0, "Salaried - private company", "Bank call centre", 2, 30000,
      "Two-wheeler loan", "Scooter for work", 85000, "vehicle_2w", 100000, 36, SAL,
      g=person("g_", "Harjeet Singh", "Parent", "Salaried - government", 90000, score=790)),
    # Co-applicant lifts a weak applicant
    S("Vinod Shetty", 45, "Man", "Karnataka", "Tier 2", "Married", 2, "Salaried - private company", "Hotel manager", 14, 55000,
      "Car loan", "Family car", 600000, "vehicle_car", 750000, 60, SAL, rep(640, late30=1, util=70, enq=3),
      co=person("co_", "Asha Shetty", "Spouse", "Salaried - government", 85000, score=785)),
    # Homemakers: no income (spouse co-applicant), and each source of income
    S("Rekha Devi", 39, "Woman", "Uttar Pradesh", "Tier 3", "Married", 2, "Homemaker", "", 0, 0, "Gold loan",
      "Son's school fees", 60000, "gold", 90000, 12, ["aadhaar", "voter_id", "bank_statement"],
      co=person("co_", "Shyam Lal", "Spouse", "Gig or daily-wage worker", 18000, none=True, pan=False)),
    S("Smita Kulkarni", 35, "Woman", "Maharashtra", "Tier 2", "Married", 2, "Homemaker", "Home tuition, classes 5 to 8", 6,
      16000, "Two-wheeler loan", "Scooter to reach students", 70000, "vehicle_2w", 85000, 24, ["pan", "aadhaar", "bank_statement"],
      more={"home_income_source": "Tuition or coaching from home", "income_received_via": "UPI"}),
    S("Laxmi Bai", 42, "Woman", "Madhya Pradesh", "Tier 3", "Married", 3, "Homemaker", "SHG pickle making", 4, 9000,
      "Gold loan", "Pickle jars and spices in bulk", 40000, "gold", 55000, 12, ["aadhaar", "voter_id", "bank_statement"],
      rep(705, total=2, emi=1200, sanc=60000, hist=48, avg=20),
      more={"home_income_source": "Self-help group (SHG) activity", "income_received_via": "Bank transfer"}),
    S("Kamala Pillai", 63, "Woman", "Kerala", "Tier 2", "Widowed", 0, "Homemaker", "Family pension", 8, 21000,
      "Personal loan", "Cataract surgery", 100000, "fd", 150000, 24, ["pan", "aadhaar", "pension_order", "bank_statement"],
      rep(790, total=1, active=0, emi=0, sanc=100000, hist=120, avg=120, enq=0),
      more={"home_income_source": "Pension or family pension", "income_received_via": "Bank transfer"}),
    S("Usha Mehta", 58, "Woman", "Gujarat", "Tier 1", "Married", 0, "Homemaker", "Interest on fixed deposits", 10, 12000,
      "Personal loan", "Grandson's admission", 150000, "fd", 400000, 12, ["pan", "aadhaar", "bank_statement"],
      more={"home_income_source": "Interest on deposits", "income_received_via": "Bank transfer"}),
    S("Shabnam Begum", 34, "Woman", "Kerala", "Tier 3", "Married", 2, "Homemaker", "Husband works in Dubai", 5, 30000,
      "Consumer durable loan", "Washing machine", 30000, "product", 34000, 12, ["pan", "aadhaar", "bank_statement"],
      more={"home_income_source": "Money sent by a family member", "income_received_via": "Bank transfer"}),
    # Farmers: leased land with KCC, owned and leased
    S("Balwinder Singh", 37, "Man", "Punjab", "Tier 3", "Married", 2, "Farmer", "", 15, 30000, "Two-wheeler loan",
      "Motorcycle for the farm", 80000, "vehicle_2w", 95000, 36,
      ["pan", "aadhaar", "land_record", "kcc_passbook", "bank_statement", "driving_licence"],
      rep(735, total=2, emi=2500, sanc=300000, hist=72),
      more={"farm_land_acres": 6, "farm_land_ownership": "Leased", "farm_activity": "Wheat and paddy", "has_kcc": True}),
    S("Ramesh Patil", 55, "Man", "Maharashtra", "Tier 3", "Married", 3, "Farmer", "", 30, 40000, "Personal loan",
      "Daughter's wedding", 200000, "fd", 250000, 24, ["pan", "aadhaar", "land_record", "kcc_passbook", "bank_statement"],
      rep(758, total=3, emi=3000, sanc=400000, hist=150),
      more={"farm_land_acres": 8, "farm_land_ownership": "Owned and leased", "farm_activity": "Sugarcane", "has_kcc": True}),
    # Tenure limited by age
    S("Mohan Das", 62, "Man", "West Bengal", "Tier 1", "Married", 0, "Retired", "Retired bank officer", 0, 60000, "Home loan",
      "Smaller flat near family", 2000000, "home", 3500000, 150, ["pan", "aadhaar", "passport", "pension_order", "bank_statement"],
      rep(800, total=4, active=0, emi=0, sanc=1500000, hist=260, avg=100, enq=0)),
    S("Prakash Jha", 54, "Man", "Bihar", "Tier 2", "Married", 2, "Salaried - government", "Post office", 30, 70000, "Home loan",
      "Flat in Patna", 1500000, "home", 2500000, 66, SAL, rep(742, emi=5000)),
    S("Jagdish Prasad", 58, "Man", "Uttar Pradesh", "Tier 2", "Married", 1, "Self-employed - business owner", "Sweet shop",
      25, 85000, "Home loan", "Ground-floor house", 1800000, "home", 3000000, 78, BIZ, rep(771, emi=4000),
      more=biz(6800000, 100000, 0, 12)),
    # Gender, region and age spread
    S("Kiran Shinde", 28, "Other", "Maharashtra", "Tier 1", "Single", 0, "Salaried - private company", "Fashion retail", 4,
      42000, "Two-wheeler loan", "Scooter", 95000, "vehicle_2w", 110000, 36, SAL, rep(748)),
    S("Alex D'Souza", 33, "Prefer not to say", "Goa", "Tier 2", "Single", 0, "Self-employed - professional",
      "Freelance graphic designer", 6, 70000, "Personal loan", "New computer and software", 250000, "fd", 300000, 36,
      ["pan", "aadhaar", "itr", "bank_statement"], rep(776), more=biz(1680000, 60000, 0)),
    S("Lalremruati Sailo", 30, "Woman", "Mizoram", "Tier 3", "Married", 1, "Salaried - government", "State health department",
      6, 45000, "Two-wheeler loan", "Scooter", 90000, "vehicle_2w", 100000, 36, SAL, rep(722)),
    S("Bilal Ahmad", 35, "Man", "Jammu and Kashmir", "Tier 2", "Married", 2, "Self-employed - business owner", "Dry fruit trading",
      10, 70000, "Gold loan", "Walnut stock after harvest", 300000, "gold", 420000, 12, BIZ, rep(698, util=45),
      more=biz(5600000, 80000, 0, 12)),
    S("Rahul Paswan", 19, "Man", "Delhi", "Tier 1", "Single", 0, "Gig or daily-wage worker", "Quick-commerce delivery rider",
      1, 20000, "Two-wheeler loan", "Electric scooter for deliveries", 85000, "vehicle_2w", 100000, 36,
      ["aadhaar", "driving_licence", "bank_statement", "payout_statement"]),
    S("Ritu Bansal", 34, "Woman", "Haryana", "Tier 1", "Married", 1, "Self-employed - professional", "Paediatric clinic", 6,
      220000, "Car loan", "Car for home visits", 1200000, "vehicle_car", 1400000, 60, BIZ + ["driving_licence"], rep(812),
      more=biz(5280000, 300000, 0, 12)),
    S("Tarun Malik", 29, "Man", "Haryana", "Tier 2", "Single", 0, "Salaried - private company", "Sales executive", 4, 40000,
      "Two-wheeler loan", "Bike", 100000, "vehicle_2w", 115000, 36, SAL, rep(724, enq=6, new=2)),
    S("Sushma Hegde", 66, "Woman", "Karnataka", "Tier 2", "Married", 0, "Retired", "Retired school principal", 0, 55000,
      "Gold loan", "Grandchild's wedding gift", 250000, "gold", 300000, 12, ["pan", "aadhaar", "pension_order", "bank_statement"],
      rep(788, total=2, active=0, emi=0, sanc=300000, hist=180, avg=90, enq=0)),
    S("Anil Kujur", 43, "Man", "Chhattisgarh", "Tier 3", "Married", 3, "Gig or daily-wage worker", "Mason, daily wages", 12,
      16000, "Consumer durable loan", "Water pump", 25000, "product", 28000, 12, ["aadhaar", "voter_id", "bank_statement"]),
    S("Nisha Verma", 27, "Woman", "Uttarakhand", "Tier 2", "Single", 0, "Self-employed - professional", "Physiotherapist",
      3, 45000, "Business loan", "Clinic equipment", 500000, "none", None, 60, ["pan", "aadhaar", "itr", "bank_statement"],
      rep(768, total=2, emi=3500, hist=48), more=biz(1080000, 50000, 0)),
    S("Joseph Fernandes", 50, "Man", "Goa", "Tier 2", "Married", 2, "Self-employed - business owner", "Fishing boat owner",
      22, 65000, "Loan against property", "New boat engine", 1000000, "property_res", 3000000, 120, BIZ,
      rep(705, late30=1, util=50, emi=7000), more=biz(5200000, 45000, 1, 12)),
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
    return out + EXTRAS + SCENARIOS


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
