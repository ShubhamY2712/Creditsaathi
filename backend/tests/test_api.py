"""Backend checks. Uses a temporary SQLite file."""
import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

NO_HISTORY = {"no_credit_history": True, "bureau_score": None}
RAVI = {
    "name_tag": "Test - Ravi K", "date_of_birth": "1999-04-12", "state": "Maharashtra", "gender": "Man",
    "homemaker": False, "marital_status": "Single", "dependents": 0, "city_tier": "Tier 2",
    "employment_type": "Self-employed - business owner", "employer_or_business": "Mobile repair shop",
    "years_in_work": 4, "monthly_income": 28000,
    "loan_type": "Two-wheeler loan", "loan_purpose": "Scooter for deliveries", "loan_amount": 60000,
    "collateral_type": "vehicle_2w", "asset_value": 80000, "tenure_months": 24,
    "pan": True, "pan_number": "ABCPK1234F", "aadhaar": True, "aadhaar_last4": "4821", "driving_licence": True,
    "bank_statement": True, "bureau_consent": True, **NO_HISTORY,
}
MEENA = {**RAVI, "name_tag": "Test - Meena S", "date_of_birth": "1985-02-11", "gender": "Woman",
         "employment_type": "Salaried - private company", "monthly_income": 52000, "loan_type": "Personal loan",
         "loan_amount": 150000, "collateral_type": "fd", "asset_value": 200000, "tenure_months": 36,
         "salary_slips": True, "no_credit_history": False, "bureau_score": 742, "pri_total_loans": 3,
         "pri_active_loans": 1, "pri_outstanding": 85000, "pri_sanctioned": 240000, "pri_disbursed": 230000,
         "pri_emi": 6500, "avg_loan_age_months": 16, "credit_history_months": 38, "enquiries": 2}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["model_name"] == "CreditSaathi Risk Model v1.0"


def test_two_wheeler_matches_model_and_crud(client):
    r = client.post("/applicants", json=RAVI)
    assert r.status_code == 201, r.text
    a = r.json()
    # Same model inputs as the README's Ravi example -> same scores
    assert a["creditsaathi"]["score"] == 794 and a["creditsaathi"]["approved"]
    assert not a["traditional"]["approved"]
    assert a["transfer"]["se_only"]["score"] == 745 and a["transfer"]["with_transfer"]["score"] == 787
    # No CIBIL score: priced mid-range for a two-wheeler (9.5%-24%) -> 16.75%
    assert a["inputs"]["interest_rate"] == 16.75 and a["loan"]["ltv"] == 75.0 and a["loan"]["emi"] == 2959
    assert "Self-employed" in a["groups"]
    aid = a["id"]
    edited = client.put(f"/applicants/{aid}", json={**RAVI, "loan_amount": 75000}).json()
    assert edited["creditsaathi"]["score"] != 794
    assert client.delete(f"/applicants/{aid}").status_code == 204
    assert client.get(f"/applicants/{aid}").status_code == 404


def test_personal_loan_is_secured_and_priced_by_collateral_and_score(client):
    a = client.post("/applicants", json=MEENA).json()
    assert a["loan"]["secured"] and a["loan"]["ltv"] == 75.0
    assert a["inputs"]["interest_rate"] == 8.2  # FD-backed, CIBIL 742 -> 7.5% + 35% of the 2-point range
    notes = a["creditsaathi"]["why"]["raised_score"] + a["creditsaathi"]["why"]["lowered_score"]
    assert not any("vehicle" in n for n in notes)


def test_unsecured_education_loan_counts_as_full_ltv(client):
    a = client.post("/applicants", json=STUDENT).json()
    assert a["loan"]["secured"] is False and a["loan"]["ltv"] is None


def test_affordability_declines_both(client):
    a = client.post("/applicants", json={**MEENA, "monthly_income": 6000}).json()
    assert not a["traditional"]["approved"] and not a["creditsaathi"]["approved"]
    assert "monthly income" in a["creditsaathi"]["why"]["summary"]


def test_traditional_bank_rules(client):
    late = client.post("/applicants", json={**MEENA, "late_90_24m": 1}).json()
    assert not late["traditional"]["approved"] and "90+ days late" in late["traditional"]["why"]
    no_proof = client.post("/applicants", json={**MEENA, "salary_slips": False, "bank_statement": False}).json()
    assert not no_proof["traditional"]["approved"] and "income proof" in no_proof["traditional"]["why"]


STUDENT = {**MEENA, "name_tag": "Test - Student", "date_of_birth": "2004-01-01", "employment_type": "Student",
           "monthly_income": 0, "salary_slips": False, "loan_type": "Education loan", "loan_amount": 600000,
           "tenure_months": 84, "collateral_type": "none", "asset_value": None, "no_credit_history": True, "bureau_score": None,
           "has_co_applicant": True, "co_name": "Parent", "co_relation": "Parent",
           "co_occupation": "Salaried - government", "co_monthly_income": 90000, "co_existing_emi": 5000,
           "co_bureau_score": 760, "co_pan": True, "co_aadhaar": True, "co_total_loans": 4, "co_active_loans": 1,
           "co_outstanding": 150000, "co_sanctioned": 900000, "co_disbursed": 880000, "co_credit_history_months": 140,
           "co_avg_loan_age_months": 60, "co_enquiries": 1,
           "edu_course": "M.Tech", "edu_institute": "NIT Bhopal", "edu_location": "India", "edu_course_months": 24,
           "edu_total_cost": 700000, "edu_admission_letter": True}


def test_student_needs_co_applicant_and_incomes_combine(client):
    r = client.post("/applicants", json={**STUDENT, "has_co_applicant": False})
    assert r.status_code == 422 and "co-applicant" in r.json()["detail"][0]["message"]
    a = client.post("/applicants", json=STUDENT).json()
    # EMI on 6 lakh, 84 months, 10.5% plus the parent's 5,000 EMI, over the parent's 90,000 income
    assert a["loan"]["foir"] == pytest.approx((a["loan"]["emi"] + 5000) / 90000 * 100, abs=0.1)
    assert a["traditional"]["approved"] and "co-applicant's score 760" in a["traditional"]["why"]
    # Repayment starts after the course plus a year; that interest is added to what is repaid
    assert a["loan"]["moratorium_months"] == 36 and a["loan"]["repay_amount"] > 600000
    # The model scores the parent too, and CreditSaathi can lend on them
    co = a["creditsaathi"]["why"]["co_applicant"]
    assert co["score"] >= 760 and a["creditsaathi"]["approved"] and "co-applicant" in a["creditsaathi"]["why"]["summary"]
    assert {"Tier 2 city", "Single"} <= set(a["groups"])


def test_education_rules(client):
    # Above Rs 4 lakh the student pays 5% of the cost in India: 7 lakh cost -> at most 6.65 lakh
    r = client.post("/applicants", json={**STUDENT, "loan_amount": 690000})
    assert r.status_code == 422 and "at most Rs 665,000" in r.json()["detail"][0]["message"]
    a = client.post("/applicants", json={**STUDENT, "edu_admission_letter": False}).json()
    assert not a["traditional"]["approved"] and not a["creditsaathi"]["approved"]
    assert "admission letter" in a["traditional"]["why"]


def test_co_applicant_must_carry_the_loan_alone(client):
    a = client.post("/applicants", json={**STUDENT, "co_monthly_income": 14000, "monthly_income": 30000}).json()
    assert a["loan"]["co_foir"] > 50
    assert not a["traditional"]["approved"] and not a["creditsaathi"]["approved"]


BIZ = {**RAVI, "name_tag": "Test - Shop", "loan_type": "Business loan", "loan_amount": 200000, "collateral_type": "none",
       "asset_value": None, "tenure_months": 36, "years_in_work": 2, "monthly_income": 60000,
       "biz_turnover": 2400000, "biz_gst_registered": True, "biz_gst_months_filed": 12, "biz_avg_balance": 45000,
       "biz_bounces_6m": 0, "no_credit_history": False, "bureau_score": 760, "pri_total_loans": 1,
       "pri_sanctioned": 100000, "pri_disbursed": 100000, "credit_history_months": 30, "avg_loan_age_months": 20}


def test_business_loan_bank_rules(client):
    r = client.post("/applicants", json={**BIZ, "biz_turnover": None})
    assert r.status_code == 422 and "turnover" in r.json()["detail"][0]["message"]
    a = client.post("/applicants", json=BIZ).json()
    assert not a["traditional"]["approved"]
    assert "business running 2 year(s)" in a["traditional"]["why"] and "income tax returns" in a["traditional"]["why"]


def test_cash_flow_route(client):
    # Score 732: below the line of 760, above the cash-flow guardrail of 720
    a = client.post("/applicants", json=BIZ).json()
    assert a["creditsaathi"]["score"] == 732 and a["creditsaathi"]["approved"]
    assert a["creditsaathi"]["why"]["summary"].startswith("Approved on cash flow")
    b = client.post("/applicants", json={**BIZ, "biz_bounces_6m": 2}).json()
    assert not b["creditsaathi"]["approved"] and "2 bounced payment(s)" in b["creditsaathi"]["why"]["cash_flow"]
    c = client.post("/applicants", json={**BIZ, "enquiries": 3}).json()
    assert c["creditsaathi"]["score"] < 720 and not c["creditsaathi"]["approved"]


@pytest.mark.parametrize("change", [
    {"date_of_birth": "1970-01-01"}, {"state": "Kerala"}, {"gender": "Woman"}, {"homemaker": True},
    {"loan_purpose": "Anything"}, {"pan_number": "ABCPK9999Z"}, {"marital_status": "Married", "dependents": 3},
    {"city_tier": "Tier 1"}, {"has_co_applicant": True, "co_name": "Sita", "co_relation": "Spouse",
                              "co_occupation": "Homemaker", "co_monthly_income": 10000}])
def test_audit_and_detail_fields_never_change_score(client, change):
    base = client.post("/applicants", json=RAVI).json()["creditsaathi"]["score"]
    assert client.post("/applicants", json={**RAVI, **change}).json()["creditsaathi"]["score"] == base


def test_summaries_match_saved(client):
    rows = client.get("/applicants").json()
    ov = client.get("/overview").json()
    assert ov["total"] == len(rows)
    assert ov["approved"]["creditsaathi"] == sum(a["creditsaathi"]["approved"] for a in rows)
    groups = {g["key"]: g for g in client.get("/fairness").json()["groups"]}
    assert groups["self_employed"]["count"] == sum("Self-employed" in a["groups"] for a in rows)
    assert client.get("/transfer").json()["totals"]["n"] == groups["self_employed"]["count"]


@pytest.mark.parametrize("change, message", [
    ({"pan_number": "12345"}, "PAN number must look like"),
    ({"aadhaar_last4": "12"}, "last 4 digits of the Aadhaar"),
    ({"bureau_consent": False}, "credit bureau check"),
    ({"asset_value": None}, "Enter the on-road price"),
    ({"loan_amount": 78000}, "at most 95% of the on-road price"),
    ({"tenure_months": 72}, "Tenure must be between 12 and 60"),
    ({"date_of_birth": "1962-01-01", "employment_type": "Salaried - government", "tenure_months": 60},
     "age limit banks use"),
    ({"date_of_birth": "2015-01-01"}, "between 18 and 100"),
])
def test_bad_input_422_with_clear_message(client, change, message):
    r = client.post("/applicants", json={**RAVI, **change})
    assert r.status_code == 422 and message in r.json()["detail"][0]["message"], r.text


HOME = {**MEENA, "name_tag": "Test - First home", "date_of_birth": "1996-05-05", "employment_type": "Salaried - private company",
        "monthly_income": 90000, "loan_type": "Home loan", "loan_amount": 2500000, "collateral_type": "home",
        "asset_value": 3200000, "tenure_months": 240, "no_credit_history": True, "bureau_score": None}
UNCLE = {"has_guarantor": True, "g_name": "Uncle", "g_relation": "Other relative", "g_occupation": "Salaried - government",
         "g_monthly_income": 150000, "g_existing_emi": 0, "g_bureau_score": 790, "g_pan": True, "g_aadhaar": True,
         "g_total_loans": 4, "g_active_loans": 1, "g_outstanding": 200000, "g_sanctioned": 1500000, "g_disbursed": 1500000,
         "g_credit_history_months": 180, "g_avg_loan_age_months": 70, "g_enquiries": 0}


def test_guarantor_required_only_where_banks_ask(client):
    r = client.post("/applicants", json=HOME)
    assert r.status_code == 422 and "guarantor" in r.json()["detail"][0]["message"]
    # A two-wheeler with no credit history is secured by the vehicle: no guarantor needed
    assert client.post("/applicants", json=RAVI).status_code == 201


def test_guarantor_is_scored_but_income_not_added(client):
    a = client.post("/applicants", json={**HOME, **UNCLE}).json()
    g = a["creditsaathi"]["why"]["guarantor"]
    assert g["score"] >= 760 and a["loan"]["g_foir"] < 50
    # Income for affordability is the applicant's alone
    assert a["loan"]["foir"] == pytest.approx(a["loan"]["total_emi"] / 90000 * 100, abs=0.1)
    weak = client.post("/applicants", json={**HOME, **UNCLE, "g_monthly_income": 20000}).json()
    assert not weak["traditional"]["approved"] and not weak["creditsaathi"]["approved"]
    assert "guarantor" in weak["traditional"]["why"]


def test_homemaker_income_needs_a_source(client):
    hm = {**RAVI, "name_tag": "Test - Homemaker", "employment_type": "Homemaker", "homemaker": True, "monthly_income": 12000}
    r = client.post("/applicants", json=hm)
    assert r.status_code == 422 and "income comes from" in r.json()["detail"][0]["message"]
    a = client.post("/applicants", json={**hm, "home_income_source": "Home-based business (tiffin, tailoring, beauty, crafts)",
                                         "income_received_via": "UPI"}).json()
    assert "Self-employed" in a["groups"] and a["transfer"] is not None


def test_reasons_and_how_to_improve(client):
    a = client.post("/applicants", json={**MEENA, "monthly_income": 16000}).json()
    for side in ("traditional", "creditsaathi"):
        e = a["explain"][side]
        assert any("lenders allow up to 50%" in r for r in e["reasons"])
        assert any(t.startswith("Ask for about ₹") for t in e["improve"])
    b = client.post("/applicants", json=RAVI).json()
    assert any("not to self-employed applicants" in r for r in b["explain"]["traditional"]["reasons"])
    assert b["explain"]["creditsaathi"]["reasons"][0] == "Score 794 clears the approval line of 760."
