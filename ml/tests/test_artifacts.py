"""Checks on the saved model files the backend will load. Run: pytest ml/tests"""
import json
import sys
from pathlib import Path

import pytest

ART = Path(__file__).resolve().parents[1] / "artifacts"
sys.path.insert(0, str(ART))
from preprocess import MODEL_COLUMNS, form_to_features  # noqa: E402
from scorer import Scorer, _inr, traditional_decision  # noqa: E402

RAVI = {  # self-employed, no credit history
    "name_tag": "Ravi K", "date_of_birth": "1999-04-12", "state": "Maharashtra",
    "employment_type": "Self-employed", "loan_amount": 480000, "asset_cost": 620000,
    "aadhaar": True, "pan": True, "voter_id": False, "driving_licence": True, "passport": False,
    "no_credit_history": True, "bureau_score": None,
    **{f"{p}_{f}": 0 for p in ("pri", "sec") for f in
       ("total_loans", "active_loans", "overdue_loans", "outstanding", "sanctioned", "disbursed", "emi")},
    "new_loans_6m": 0, "missed_payment_loans_6m": 0, "avg_loan_age_months": 0,
    "credit_history_months": 0, "enquiries": 0,
}
MEENA = {**RAVI, "name_tag": "Meena S", "employment_type": "Salaried", "loan_amount": 55000,
         "asset_cost": 72000, "no_credit_history": False, "bureau_score": 742,
         "pri_total_loans": 3, "pri_active_loans": 1, "pri_outstanding": 85000, "pri_sanctioned": 240000,
         "pri_disbursed": 230000, "pri_emi": 6500, "avg_loan_age_months": 16, "credit_history_months": 38}


@pytest.fixture(scope="module")
def scorer():
    return Scorer(ART)


def test_model_inputs_match_preprocess(scorer):
    for booster in scorer.models.values():
        assert booster.feature_names == MODEL_COLUMNS


def test_model_name_and_version(scorer):
    assert scorer.config["model_name"] == "CreditSaathi Risk Model v1.0"
    assert scorer.config["model_version"] == "1.0"
    result = scorer.score(MEENA)
    assert result["model_name"] == "CreditSaathi Risk Model v1.0" and result["model_version"] == "1.0"
    for cfg in scorer.config["models"].values():
        assert cfg["file"].startswith("creditsaathi_risk_model_v1.0") and (ART / cfg["file"]).exists()


def test_config_has_all_thresholds(scorer):
    cfg = scorer.config
    assert cfg["traditional_rule"]["bureau_cutoff"] == 700
    for key in ("main", "se_only", "transfer"):
        assert 0 < cfg["models"][key]["pd_threshold"] < 1
        assert 300 <= cfg["models"][key]["score_cutoff"] <= 900


def test_two_applicants_get_different_scores(scorer):
    assert scorer.score(RAVI)["creditsaathi"]["score"] != scorer.score(MEENA)["creditsaathi"]["score"]


def test_scoring_is_repeatable(scorer):
    assert scorer.score(MEENA) == scorer.score(MEENA)


@pytest.mark.parametrize("change", [{"bureau_score": 320}, {"bureau_score": 890}, {"bureau_score": None},
                                    {"date_of_birth": "1960-01-01"}, {"state": "Kerala"},
                                    {"gender": "Woman"}, {"homemaker": True}])
def test_audit_fields_and_bureau_score_never_change_creditsaathi(scorer, change):
    base = scorer.score(MEENA)["creditsaathi"]
    assert scorer.score({**MEENA, **change})["creditsaathi"] == base


def test_no_credit_history_switch_zeroes_history():
    x = form_to_features({**MEENA, "no_credit_history": True}).iloc[0]
    assert x["pri_total_loans"] == 0 and x["pri_outstanding"] == 0 and x["credit_history_months"] == 0


def test_ltv_is_calculated():
    assert form_to_features(RAVI).iloc[0]["ltv"] == pytest.approx(77.42, abs=0.01)


def test_more_overdue_or_missed_payments_never_raise_score(scorer):
    def s(**kw):
        return scorer.score({**MEENA, **kw})["creditsaathi"]["score"]
    assert s(pri_overdue_loans=0) >= s(pri_overdue_loans=1) >= s(pri_overdue_loans=3)
    assert s(missed_payment_loans_6m=0) >= s(missed_payment_loans_6m=2)
    assert s(enquiries=0) >= s(enquiries=6)


def test_giving_kyc_documents_never_lowers_score(scorer):
    for doc in ("aadhaar", "pan", "voter_id", "driving_licence", "passport"):
        lo = scorer.score({**MEENA, doc: False})["creditsaathi"]["score"]
        hi = scorer.score({**MEENA, doc: True})["creditsaathi"]["score"]
        assert hi >= lo, doc


def test_traditional_rule():
    cut = 700
    assert traditional_decision(742, "Self-employed", False, cut)
    assert not traditional_decision(650, "Salaried", True, cut)
    assert traditional_decision(float("nan"), "Salaried", True, cut)
    assert not traditional_decision(float("nan"), "Salaried", False, cut)
    assert not traditional_decision(float("nan"), "Self-employed", True, cut)


def test_traditional_notes(scorer):
    assert "no bureau score" in scorer.score(RAVI)["traditional"]["why"]
    assert "742" in scorer.score(MEENA)["traditional"]["why"]


def test_transfer_only_for_self_employed(scorer):
    r = scorer.score(RAVI)
    assert r["transfer"] is not None
    assert {"se_only", "with_transfer"} == set(r["transfer"])
    assert scorer.score(MEENA)["transfer"] is None


def all_results(r):
    out = [r["creditsaathi"]]
    return out + list(r["transfer"].values()) if r["transfer"] else out


def test_decision_matches_shown_score(scorer):
    for form in (RAVI, MEENA):
        r = scorer.score(form)
        for key, res in zip(("main", "se_only", "transfer"), all_results(r)):
            assert 300 <= res["score"] <= 900
            assert res["approved"] == (res["score"] >= scorer.config["models"][key]["score_cutoff"])


def test_why_notes_are_filled(scorer):
    for form in (RAVI, MEENA):
        for res in all_results(scorer.score(form)):
            note = res["why"]
            assert note["summary"] and note["raised_score"] and "{" not in note["text"]


def test_bad_input_rejected():
    with pytest.raises(ValueError):
        form_to_features({**MEENA, "employment_type": "Student"})
    with pytest.raises(ValueError):
        form_to_features({**MEENA, "asset_cost": 0})


def test_features_json_covers_model_fields():
    fields = {f["name"] for f in json.loads((ART / "features.json").read_text(encoding="utf-8"))["fields"]}
    needed = set(MEENA) - {"name_tag", "date_of_birth", "state"}
    assert {"gender", "homemaker"} <= fields
    assert needed <= fields


def test_reason_codes_cover_every_model_column():
    rc = json.loads((ART / "reason_codes.json").read_text(encoding="utf-8"))
    assert set(rc["column_to_reason"]) == set(MODEL_COLUMNS)
    assert set(rc["column_to_reason"].values()) <= set(rc["reasons"])


def test_indian_money_format():
    assert _inr(480000) == "₹4,80,000"
    assert _inr(12345678) == "₹1,23,45,678"
    assert _inr(999) == "₹999"


def test_out_of_range_loan_is_flagged(scorer):
    assert scorer.score(RAVI)["warnings"]  # ₹4,80,000 car loan, far above the two-wheeler data
    assert scorer.score(MEENA)["warnings"] == []
