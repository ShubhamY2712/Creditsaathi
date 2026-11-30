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
           "co_bureau_score": 760}


def test_student_needs_co_applicant_and_incomes_combine(client):
    r = client.post("/applicants", json={**STUDENT, "has_co_applicant": False})
    assert r.status_code == 422 and "co-applicant" in r.json()["detail"][0]["message"]
    a = client.post("/applicants", json=STUDENT).json()
    # EMI on 6 lakh, 84 months, 10.5% plus the parent's 5,000 EMI, over the parent's 90,000 income
    assert a["loan"]["foir"] == pytest.approx((a["loan"]["emi"] + 5000) / 90000 * 100, abs=0.1)
    assert a["traditional"]["approved"] and "co-applicant's score 760" in a["traditional"]["why"]
    assert {"Tier 2 city", "Single"} <= set(a["groups"])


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
