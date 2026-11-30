"""Backend checks from README section 10. Uses a temporary SQLite file."""
import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

RAVI = {
    "name_tag": "Test - Ravi K", "date_of_birth": "1999-04-12", "state": "Maharashtra",
    "gender": "Man", "homemaker": False, "employment_type": "Self-employed",
    "loan_amount": 60000, "asset_cost": 80000,
    "aadhaar": True, "pan": True, "voter_id": False, "driving_licence": True, "passport": False,
    "no_credit_history": True, "bureau_score": None,
    **{f"{p}_{k}": 0 for p in ("pri", "sec")
       for k in ("total_loans", "active_loans", "overdue_loans", "outstanding", "sanctioned", "disbursed", "emi")},
    "new_loans_6m": 0, "missed_payment_loans_6m": 0,
    "avg_loan_age_months": 0, "credit_history_months": 0, "enquiries": 0,
}
MEENA = {**RAVI, "name_tag": "Test - Meena S", "date_of_birth": "1985-02-11", "gender": "Woman",
         "employment_type": "Salaried", "loan_amount": 55000, "asset_cost": 72000,
         "no_credit_history": False, "bureau_score": 742, "pri_total_loans": 3, "pri_active_loans": 1,
         "pri_outstanding": 85000, "pri_sanctioned": 240000, "pri_disbursed": 230000, "pri_emi": 6500,
         "avg_loan_age_months": 16, "credit_history_months": 38}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["model_name"] == "CreditSaathi Risk Model v1.0"


def test_ravi_matches_model_and_crud(client):
    r = client.post("/applicants", json=RAVI)
    assert r.status_code == 201
    a = r.json()
    assert a["creditsaathi"]["score"] == 794 and a["creditsaathi"]["approved"]
    assert not a["traditional"]["approved"]
    assert a["transfer"]["se_only"]["score"] == 745 and a["transfer"]["with_transfer"]["score"] == 787
    assert "Under 30" in a["groups"] and "Self-employed" in a["groups"]
    aid = a["id"]
    assert client.get(f"/applicants/{aid}").json()["name_tag"] == "Test - Ravi K"
    edited = client.put(f"/applicants/{aid}", json={**RAVI, "loan_amount": 75000}).json()
    assert edited["creditsaathi"]["score"] != 794
    assert client.delete(f"/applicants/{aid}").status_code == 204
    assert client.get(f"/applicants/{aid}").status_code == 404


def test_different_applicants_different_scores(client):
    a = client.post("/applicants", json=RAVI).json()
    b = client.post("/applicants", json=MEENA).json()
    assert a["creditsaathi"]["score"] != b["creditsaathi"]["score"]
    assert b["traditional"]["approved"] and b["transfer"] is None


@pytest.mark.parametrize("change", [
    {"bureau_score": 820, "no_credit_history": False}, {"date_of_birth": "1970-01-01"},
    {"state": "Kerala"}, {"gender": "Woman"}, {"homemaker": True}])
def test_audit_fields_never_change_score(client, change):
    base = client.post("/applicants", json=RAVI).json()["creditsaathi"]["score"]
    assert client.post("/applicants", json={**RAVI, **change}).json()["creditsaathi"]["score"] == base


def test_summaries_match_saved(client):
    rows = client.get("/applicants").json()
    ov = client.get("/overview").json()
    assert ov["total"] == len(rows)
    assert ov["approved"]["creditsaathi"] == sum(a["creditsaathi"]["approved"] for a in rows)
    assert ov["approved"]["traditional"] == sum(a["traditional"]["approved"] for a in rows)
    groups = {g["key"]: g for g in client.get("/fairness").json()["groups"]}
    assert groups["self_employed"]["count"] == sum(a["inputs"]["employment_type"] == "Self-employed" for a in rows)
    assert groups["homemakers"]["count"] == sum(a["audit"]["homemaker"] for a in rows)
    assert "employment_not_stated" in groups
    tr = client.get("/transfer").json()
    assert tr["totals"]["n"] == groups["self_employed"]["count"]


def test_search(client):
    assert all("Meena" in a["name_tag"] for a in client.get("/applicants", params={"search": "meena"}).json())


def test_bad_input_422_with_clear_message(client):
    r = client.post("/applicants", json={**RAVI, "asset_cost": 0})
    assert r.status_code == 422
    assert "Asset (vehicle) cost must be at least" in r.json()["detail"][0]["message"]
    assert client.post("/applicants", json={**RAVI, "employment_type": "Farmer"}).status_code == 422
    r = client.post("/applicants", json={**RAVI, "loan_amount": 90000})
    assert r.status_code == 422 and "more than the vehicle cost" in r.json()["detail"][0]["message"]


def test_meta_fields_is_features_json(client):
    names = [f["name"] for f in client.get("/meta/fields").json()["fields"]]
    assert "homemaker" in names and "loan_amount" in names
