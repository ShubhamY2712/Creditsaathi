# CreditSaathi Risk Model v1.0 — Model Card

**Name:** CreditSaathi Risk Model v1.0 · **Version:** 1.0 · **Trained:** 27 Nov 2026

**Files** (`ml/artifacts/`): `creditsaathi_risk_model_v1.0.json` (main model, scores every applicant), `creditsaathi_risk_model_v1.0_se_only.json` and `creditsaathi_risk_model_v1.0_transfer.json` (transfer-learning screen)

## What it does
Predicts the probability *p* that a borrower **defaults on the first EMI**. The prototype turns it into a score and a decision:

- **Score** = 300 + 600 × (1 − p), rounded (300 to 900).
- **Approved** if score ≥ the approval line in `config.json` (main model: **760**, which is p ≤ 0.2332).
- **"Why" notes** come from XGBoost `pred_contribs` (per-input contributions): the top 3 inputs that raised the score and the top 2 that lowered it, written as sentences from `reason_codes.json`.

## Data
| Item | Value |
|---|---|
| Dataset | L&T Vehicle Loan Default Prediction (Kaggle `train.csv`), real Indian borrowers |
| Rows | 233,154 (`test.csv` has no labels, not used) |
| Default on first EMI | 21.7% |
| No usable bureau score | 55.7% (50.2% no bureau history + 5.5% "not scored") |
| Employment | Self-employed 127,635 · Salaried 97,858 · Not stated 7,661 |
| Split | 70 / 15 / 15 train / validation / test, stratified by employment and outcome, seed 42 |
| Loan size | Mostly two-wheeler loans: 98% between ₹26,529 and ₹95,391 (vehicle ₹47,100 to ₹1,56,016) |

No simulated data is used.

## Model
- **Algorithm:** XGBoost gradient-boosted trees (`binary:logistic`, `hist`).
- **Tuning:** 60 Optuna trials on validation AUC with early stopping.
  - Best settings: depth 5, learning rate 0.020, 1,172 trees, min child weight 59.3, subsample 0.65, column sample 0.97.
  - All trials are in `tuning.json`.
- **Monotonic rules (always true):**
  - Higher loan-to-value, more overdue loans, more missed payments or more enquiries can never raise the score.
  - Longer credit history or older loans can never lower it.
  - Giving a KYC document can never lower it.
- **29 model inputs from 25 form fields:**
  - **Loan:** loan amount, vehicle cost, LTV (calculated).
  - **Employment:** salaried / self-employed / not stated.
  - **KYC:** Aadhaar, PAN, Voter ID, driving licence, passport.
  - **Credit history:** 7 fields as main borrower, 7 as co-applicant or guarantor, plus new loans and missed payments in 6 months, average loan age, credit-history length, and enquiries.
- **Never model inputs:** bureau score (Traditional rule only), date of birth / age, state, and fairness-group fields (audit only).

## Traditional rule (baseline)
- Approve if bureau (CIBIL) score is **700 or more**. 700 is the minimum car-loan score commonly stated by Indian banks.
- With no score, approve only if the applicant is **salaried and gave a PAN**.

## Results (untouched test set, 34,974 borrowers)

### Accuracy (AUC; 0.5 = guessing)
| Model | All | No bureau score | With bureau score | KS |
|---|---|---|---|---|
| Bureau score only | 0.535 | 0.500 | 0.595 | 0.094 |
| **CreditSaathi** | **0.634** | **0.606** | **0.664** | **0.198** |
| CreditSaathi without monotonic rules | 0.635 | 0.607 | 0.665 | 0.200 |

- The monotonic rules cost 0.001 AUC.
- Five different random splits gave test AUC 0.637 ± 0.004 (0.632 to 0.643).

### Traditional vs CreditSaathi at equal risk
The approval line is set on validation data so that CreditSaathi's approved borrowers default no more often than the Traditional rule's.

| Test set | Traditional | CreditSaathi |
|---|---|---|
| Default rate among approved | 16.2% | 16.1% |
| Applicants approved | 8,354 of 34,974 (23.9%) | 20,370 of 34,974 (58.2%) |
| **Repayers approved** | **25.6%** | **62.4%** (2.4×) |
| Repayers with no bureau score approved | 3.2% | 53.6% |
| Repayers with a bureau score approved | 53.1% | 73.3% |
| Self-employed repayers approved | 21.6% | 59.3% |
| Under-30 repayers approved | 21.2% | 60.1% |

- CreditSaathi approves 13,881 test applicants that Traditional declines.
- Traditional approves 1,865 that CreditSaathi declines.

### Fairness check (gap in repayers approved; 0 = equal)
| Gap | Traditional | CreditSaathi |
|---|---|---|
| Under 30 minus 30+ | −7.3 pts | −3.9 pts |
| Self-employed minus salaried | −9.8 pts | −7.2 pts |

Gaps are smaller than Traditional's but not zero.

### Transfer learning (self-employed test applicants, 19,146)
| Model | AUC | Repayers approved | Default rate among approved |
|---|---|---|---|
| Traditional | — | 21.6% | 16.7% |
| CreditSaathi, 500 self-employed records only | 0.590 | 42.2% | 17.4% |
| **CreditSaathi + transfer** (salaried borrowers + same 500) | **0.620** | **56.2%** | 17.0% |
| Main model (all data, for reference) | 0.629 | — | — |

With five different 500-record samples, transfer won 5 of 5 times, with a mean AUC gain of +0.046.

### What drives the score (share of influence on test set)
| Input | Share of influence |
|---|---|
| LTV | 16.9% |
| Sanctioned amount (main borrower) | 9.9% |
| Overdue loans | 7.4% |
| Loan amount | 6.9% |
| Total loans | 6.7% |
| Self-employed | 6.1% |
| Aadhaar | 5.9% |
| Disbursed amount | 4.7% |
| Average loan age | 4.4% |
| Credit-history length | 4.2% |

The full list is in `metrics.json`.

## Limitations (say these to the panel)
- **Modest accuracy (AUC about 0.63).** First-EMI default on vehicle loans is hard to predict, and the data has no income, UPI, GST, bank-statement or bill data. The gain over Traditional comes from using repayment history and loan details, not from alternative data.
- **Two-wheeler data.** Applicants with car-sized loans are outside what the model learned. The scorer returns a `warnings` message for them.
- **Bureau cut-off scale.** The 700 cut-off is applied to L&T's bureau score (300 to 890, CIBIL-like), which is not exactly the CIBIL scale.
- **Untestable groups.** Gender, rural/urban, MSMEs, farmers, vendors and SHGs cannot be tested on this data.
- **Same-inputs records.** 4,522 rows share identical inputs with another borrower (different people). This is not leakage, but it is noted.
- **Prototype only.** Real lending would need consented bureau data, fresh data, and legal review of any age-based fix.

## Reproduce
```
pip install -r ml/requirements.txt
python ml/train.py --data data/train.csv      # about 12 min on 2 CPU cores
python ml/evaluate.py --data data/train.csv   # about 5 min; writes ml/reports/metrics.json
pytest ml/tests                               # 24 checks on the saved model files
```
