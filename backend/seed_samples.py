"""Add made-up sample applicants through the API (they are not real people).

Usage: python seed_samples.py [API_BASE]   e.g. http://localhost:8000 or https://<site>/api
"""
import json
import sys
import urllib.request

API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")

ZERO_HISTORY = {f"{p}_{k}": 0 for p in ("pri", "sec")
                for k in ("total_loans", "active_loans", "overdue_loans", "outstanding", "sanctioned", "disbursed", "emi")}
ZERO_HISTORY |= {"new_loans_6m": 0, "missed_payment_loans_6m": 0, "avg_loan_age_months": 0,
                 "credit_history_months": 0, "enquiries": 0}
DOCS = {"aadhaar": False, "pan": False, "voter_id": False, "driving_licence": False, "passport": False}


def person(name, dob, state, gender, employment, loan, vehicle, docs, homemaker=False, bureau=None, **history):
    return {"name_tag": name, "date_of_birth": dob, "state": state, "gender": gender, "homemaker": homemaker,
            "employment_type": employment, "loan_amount": loan, "asset_cost": vehicle,
            **DOCS, **{d: True for d in docs}, "no_credit_history": not history and bureau is None,
            "bureau_score": bureau, **ZERO_HISTORY, **history}


SAMPLES = [
    person("Ravi Kulkarni", "2000-03-14", "Maharashtra", "Man", "Self-employed", 60000, 80000,
           ["aadhaar", "pan", "driving_licence"]),
    person("Meena Sharma", "1987-07-22", "Rajasthan", "Woman", "Salaried", 55000, 72000,
           ["aadhaar", "pan", "driving_licence"], bureau=742, pri_total_loans=3, pri_active_loans=1,
           pri_outstanding=85000, pri_sanctioned=240000, pri_disbursed=230000, pri_emi=6500,
           avg_loan_age_months=16, credit_history_months=38),
    person("Anjali Patil", "1995-01-09", "Maharashtra", "Woman", "Not stated", 45000, 62000,
           ["aadhaar", "voter_id"], homemaker=True),
    person("Imran Shaikh", "1991-11-30", "Gujarat", "Man", "Self-employed", 68000, 82000,
           ["aadhaar", "pan"], bureau=655, pri_total_loans=4, pri_active_loans=2, pri_overdue_loans=1,
           pri_outstanding=120000, pri_sanctioned=210000, pri_disbursed=205000, pri_emi=7800,
           new_loans_6m=1, missed_payment_loans_6m=1, avg_loan_age_months=11, credit_history_months=29, enquiries=6),
    person("Priya Nair", "2002-05-18", "Kerala", "Woman", "Salaried", 52000, 70000,
           ["aadhaar", "pan"]),
    person("Suresh Yadav", "1980-09-02", "Uttar Pradesh", "Man", "Self-employed", 48000, 65000,
           ["aadhaar", "pan", "voter_id", "driving_licence"], bureau=712, pri_total_loans=2, pri_active_loans=0,
           pri_sanctioned=90000, pri_disbursed=90000, avg_loan_age_months=40, credit_history_months=74),
    person("Kavita Joshi", "1998-12-04", "Madhya Pradesh", "Woman", "Self-employed", 50000, 68000,
           ["aadhaar", "pan", "voter_id"]),
    person("Arjun Reddy", "1993-02-27", "Telangana", "Man", "Salaried", 78000, 88000,
           ["aadhaar", "pan", "driving_licence"], bureau=705, pri_total_loans=7, pri_active_loans=4,
           pri_overdue_loans=2, pri_outstanding=310000, pri_sanctioned=520000, pri_disbursed=500000,
           pri_emi=18500, new_loans_6m=2, missed_payment_loans_6m=2, avg_loan_age_months=9,
           credit_history_months=31, enquiries=9),
    person("Fatima Khan", "1974-06-15", "Karnataka", "Woman", "Not stated", 40000, 58000,
           ["aadhaar", "voter_id"], homemaker=True, bureau=690, pri_total_loans=1, pri_active_loans=1,
           pri_outstanding=22000, pri_sanctioned=35000, pri_disbursed=35000, pri_emi=1900,
           avg_loan_age_months=14, credit_history_months=14),
    person("Deepak Verma", "2003-08-21", "Delhi", "Man", "Self-employed", 72000, 85000,
           ["aadhaar", "driving_licence"]),
]


def post(body):
    req = urllib.request.Request(f"{API}/applicants", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


if __name__ == "__main__":
    for s in SAMPLES:
        a = post(s)
        print(f"{a['name_tag']:<16} Traditional {'Approved' if a['traditional']['approved'] else 'Declined':<9}"
              f"CreditSaathi {a['creditsaathi']['score']} {'Approved' if a['creditsaathi']['approved'] else 'Declined'}")
