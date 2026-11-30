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
