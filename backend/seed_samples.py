"""Add made-up sample applicants through the API (they are not real people).

Usage: python seed_samples.py [API_BASE]   e.g. http://localhost:8000 or https://<site>/api
"""
import json
import sys
import urllib.request

API = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")

NO_HISTORY = {"no_credit_history": True, "bureau_score": None}


def person(name, dob, state, gender, work, employer, years, income, loan_type, purpose, amount, asset, tenure,
           rate, docs, pan_number="", aadhaar_last4="", homemaker=False, history=None):
    return {"name_tag": name, "date_of_birth": dob, "state": state, "gender": gender, "homemaker": homemaker,
            "employment_type": work, "employer_or_business": employer, "years_in_work": years,
            "monthly_income": income, "loan_type": loan_type, "loan_purpose": purpose, "loan_amount": amount,
            "asset_value": asset, "tenure_months": tenure, "interest_rate": rate,
            "pan": "pan" in docs, "pan_number": pan_number, "aadhaar": "aadhaar" in docs,
            "aadhaar_last4": aadhaar_last4,
            **{d: d in docs for d in ("voter_id", "driving_licence", "passport", "salary_slips", "form_16", "itr",
                                      "bank_statement", "gst_or_udyam")},
            "bureau_consent": True, **(history or NO_HISTORY)}


def report(score, **fields):
    return {"no_credit_history": False, "bureau_score": score, **fields}


SAMPLES = [
    person("Ravi Kulkarni", "2000-03-14", "Maharashtra", "Man", "Self-employed - business owner",
           "Mobile repair shop", 4, 28000, "Two-wheeler loan", "Scooter for doorstep repairs", 60000, 80000, 24, 12,
           ["pan", "aadhaar", "driving_licence", "bank_statement"], "BQKPK4821L", "4821"),
    person("Meena Sharma", "1987-07-22", "Rajasthan", "Woman", "Salaried - private company", "Textile export firm",
           9, 52000, "Personal loan", "Daughter's wedding expenses", 150000, None, 36, 14,
           ["pan", "aadhaar", "salary_slips", "form_16"], "DFRPS7730M", "1067",
           history=report(742, pri_total_loans=3, pri_active_loans=1, pri_outstanding=85000, pri_sanctioned=240000,
                          pri_disbursed=230000, pri_emi=6500, avg_loan_age_months=16, credit_history_months=38,
                          enquiries=2)),
    person("Anjali Patil", "1995-01-09", "Maharashtra", "Woman", "Homemaker", "Home tiffin service", 2, 15000,
           "Consumer durable loan", "Refrigerator for the tiffin business", 32000, 38000, 12, 16,
           ["aadhaar", "voter_id", "bank_statement"], aadhaar_last4="5512", homemaker=True),
    person("Imran Shaikh", "1991-11-30", "Gujarat", "Man", "Self-employed - business owner", "Hardware store", 8,
           60000, "Business loan", "Stock for the festive season", 300000, None, 36, 18,
           ["pan", "aadhaar", "itr", "gst_or_udyam", "bank_statement"], "AKLPS3301Q", "9034",
           history=report(655, pri_total_loans=4, pri_active_loans=2, pri_overdue_loans=1, pri_outstanding=120000,
                          pri_sanctioned=210000, pri_disbursed=205000, pri_emi=7800, new_loans_6m=1,
                          missed_payment_loans_6m=1, late_30_12m=2, avg_loan_age_months=11,
                          credit_history_months=29, enquiries=6)),
    person("Priya Nair", "2002-05-18", "Kerala", "Woman", "Salaried - private company", "IT services company", 1,
           35000, "Education loan", "Part-time MBA", 400000, None, 60, 10.5,
           ["pan", "aadhaar", "salary_slips"], "CXNPN2210K", "7788"),
    person("Suresh Yadav", "1980-09-02", "Uttar Pradesh", "Man", "Farmer", "Wheat and sugarcane farm", 22, 25000,
           "Gold loan", "Seeds and fertiliser for the rabi crop", 120000, 180000, 12, 9.5,
           ["pan", "aadhaar", "voter_id", "bank_statement"], "EYDPY5547H", "3390",
           history=report(712, pri_total_loans=2, pri_sanctioned=90000, pri_disbursed=90000,
                          avg_loan_age_months=40, credit_history_months=74)),
    person("Arjun Reddy", "1993-02-27", "Telangana", "Man", "Salaried - private company", "Logistics company", 6,
           85000, "Car loan", "Hatchback for family use", 600000, 750000, 60, 9.5,
           ["pan", "aadhaar", "driving_licence", "salary_slips", "form_16"], "GHRPR8812D", "6120",
           history=report(705, pri_total_loans=7, pri_active_loans=4, pri_overdue_loans=2, pri_outstanding=310000,
                          pri_sanctioned=520000, pri_disbursed=500000, pri_emi=18500, new_loans_6m=2,
                          missed_payment_loans_6m=2, late_30_12m=3, avg_loan_age_months=9,
                          credit_history_months=31, enquiries=9)),
    person("Rahul Mehta", "1984-10-05", "Madhya Pradesh", "Man", "Salaried - government", "State electricity board",
           12, 110000, "Home loan", "2BHK flat in Indore", 2500000, 4000000, 240, 8.6,
           ["pan", "aadhaar", "passport", "salary_slips", "form_16", "itr"], "JKMPM1199A", "2204",
           history=report(781, pri_total_loans=5, pri_active_loans=1, pri_outstanding=140000, pri_sanctioned=900000,
                          pri_disbursed=880000, pri_emi=9200, avg_loan_age_months=44, credit_history_months=118,
                          enquiries=1)),
    person("Fatima Khan", "1974-06-15", "Karnataka", "Woman", "Homemaker", "Embroidery work from home", 6, 12000,
           "Gold loan", "Son's college fees", 60000, 90000, 12, 10,
           ["aadhaar", "voter_id"], aadhaar_last4="8841", homemaker=True,
           history=report(690, pri_total_loans=1, pri_active_loans=1, pri_outstanding=22000, pri_sanctioned=35000,
                          pri_disbursed=35000, pri_emi=1900, avg_loan_age_months=14, credit_history_months=14)),
    person("Deepak Verma", "2003-08-21", "Delhi", "Man", "Gig or daily-wage worker", "Food delivery partner", 2,
           24000, "Two-wheeler loan", "Bike for delivery work", 72000, 85000, 24, 14,
           ["aadhaar", "driving_licence", "bank_statement"], aadhaar_last4="6075"),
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
