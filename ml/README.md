# ml/ — CreditSaathi Risk Model v1.0 (for the backend team)

**Model:** CreditSaathi Risk Model v1.0 (`model_version` "1.0"), XGBoost trained on real L&T vehicle-loan data. Results and limits: `reports/MODEL_CARD.md`.

Everything the backend needs is in `artifacts/`. **Do not re-implement preprocessing or thresholds**; import them.

## Files
| File | What it is |
|---|---|
| `artifacts/creditsaathi_risk_model_v1.0.json` | Main model: CreditSaathi Risk Model v1.0 (XGBoost, all L&T borrowers); scores every applicant |
| `artifacts/creditsaathi_risk_model_v1.0_se_only.json` | Trained only on 500 self-employed records (transfer screen, "without transfer") |
| `artifacts/creditsaathi_risk_model_v1.0_transfer.json` | Salaried borrowers + the same 500 self-employed (transfer screen, "with transfer") |
| `artifacts/features.json` | All form fields: name, label, step, type, unit, min, max, help, `used_by` → serve as `GET /meta/fields` |
| `artifacts/config.json` | Model version, approval line per model, Traditional cut-off (700), why-note settings |
| `artifacts/reason_codes.json` | Sentences for the "why" notes |
| `artifacts/preprocess.py` | Form fields → model inputs (also used in training) |
| `artifacts/scorer.py` | `Scorer().score(form)` → everything `POST /applicants` needs |
| `train.py`, `evaluate.py` | Retrain and re-evaluate (needs `data/train.csv`) |
| `reports/MODEL_CARD.md` | Results and limitations — read before the panel |
| `tests/` | `pytest ml/tests` |

## Use in FastAPI
```python
import sys
sys.path.insert(0, "ml/artifacts")
from scorer import Scorer

scorer = Scorer()  # load once at startup

form = {  # field names exactly as in features.json
    "name_tag": "Meena S", "date_of_birth": "1994-02-11", "state": "Maharashtra",
    "gender": "Woman", "homemaker": False,     # audit only, never used by the model
    "employment_type": "Salaried",            # Salaried | Self-employed | Not stated
    "loan_amount": 55000, "asset_cost": 72000,  # LTV is calculated, don't send it
    "aadhaar": True, "pan": True, "voter_id": False, "driving_licence": True, "passport": False,
    "no_credit_history": False, "bureau_score": 742,  # None = "No score"
    "pri_total_loans": 3, "pri_active_loans": 1, "pri_overdue_loans": 0, "pri_outstanding": 85000,
    "pri_sanctioned": 240000, "pri_disbursed": 230000, "pri_emi": 6500,
    "sec_total_loans": 0, "sec_active_loans": 0, "sec_overdue_loans": 0, "sec_outstanding": 0,
    "sec_sanctioned": 0, "sec_disbursed": 0, "sec_emi": 0,
    "new_loans_6m": 0, "missed_payment_loans_6m": 0,
    "avg_loan_age_months": 16, "credit_history_months": 38, "enquiries": 0,
}
result = scorer.score(form)
```

`result` looks like:
```json
{
  "model_name": "CreditSaathi Risk Model v1.0",
  "model_version": "1.0",
  "traditional":  {"approved": true, "why": "Approved: bureau score 742 is at or above the cut-off of 700."},
  "creditsaathi": {"pd": 0.0963, "score": 842, "approved": true,
                   "why": {"summary": "...", "raised_score": ["..."], "lowered_score": ["..."], "text": "..."}},
  "transfer": null,
  "warnings": []
}
```

- **`transfer`** is filled only for self-employed applicants: `{"se_only": {...}, "with_transfer": {...}}`, with the same shape as `creditsaathi`.
- **`warnings`** lists inputs outside what the model learned from. For example, car-sized loans, because the data is two-wheeler loans.

Map the result to the `applicants` table:

| Column | Value |
|---|---|
| `cs_pd` | `creditsaathi.pd` |
| `cs_score` | `creditsaathi.score` |
| `cs_decision` | `creditsaathi.approved` |
| `cs_why` | `creditsaathi.why` |
| `trad_decision` | `traditional.approved` |
| `trad_why` | `traditional.why` |
| `transfer` | `transfer` |
| `model_version` | `model_version` ("1.0"; `model_name` is "CreditSaathi Risk Model v1.0") |

## Rules kept by the code
- **Never model inputs:** bureau score, date of birth, state and fairness-group fields. The tests check this.
- **Decisions are made on the shown score**, so the decision and the score always agree.
- **"No credit history"** sets every credit-history field to 0.
- **Dependencies:** `xgboost-cpu`, `numpy` and `pandas` (see `requirements.txt`). Python 3.12 works; the models were trained with XGBoost 3.4.1.
