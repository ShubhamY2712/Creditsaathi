"""Turn applicant form inputs into CreditSaathi model inputs.

The same code is used for training (L&T rows are first mapped to form fields)
and by the backend, so the model always sees inputs prepared the same way.
The backend must call this module, never re-implement it.

Never used by the model: bureau score (Traditional rule only), date of birth,
state and fairness-group fields (fairness audit only).
"""
import numpy as np
import pandas as pd

# Form fields the model needs (names match features.json).
MONEY_FIELDS = [
    "loan_amount", "asset_cost",
    "pri_outstanding", "pri_sanctioned", "pri_disbursed", "pri_emi",
    "sec_outstanding", "sec_sanctioned", "sec_disbursed", "sec_emi",
]
COUNT_FIELDS = [
    "pri_total_loans", "pri_active_loans", "pri_overdue_loans",
    "sec_total_loans", "sec_active_loans", "sec_overdue_loans",
    "new_loans_6m", "missed_payment_loans_6m", "enquiries",
]
MONTH_FIELDS = ["avg_loan_age_months", "credit_history_months"]
KYC_FIELDS = ["aadhaar", "pan", "voter_id", "driving_licence", "passport"]
CREDIT_HISTORY_FIELDS = [f for f in MONEY_FIELDS + COUNT_FIELDS + MONTH_FIELDS
                         if f not in ("loan_amount", "asset_cost")]
EMPLOYMENT_TYPES = ("Salaried", "Self-employed", "Not stated")

# Model input columns, in the exact order the models were trained with.
MODEL_COLUMNS = [
    "loan_amount", "asset_cost", "ltv",
    "self_employed", "employment_not_stated",
    *KYC_FIELDS,
    "pri_total_loans", "pri_active_loans", "pri_overdue_loans",
    "pri_outstanding", "pri_sanctioned", "pri_disbursed", "pri_emi",
    "sec_total_loans", "sec_active_loans", "sec_overdue_loans",
    "sec_outstanding", "sec_sanctioned", "sec_disbursed", "sec_emi",
    "new_loans_6m", "missed_payment_loans_6m",
    "avg_loan_age_months", "credit_history_months", "enquiries",
]


def to_model_frame(forms: pd.DataFrame) -> pd.DataFrame:
    """Form fields (one row per applicant) -> model inputs in MODEL_COLUMNS order."""
    f = forms.copy()
    if "no_credit_history" in f:
        no_hist = f["no_credit_history"].fillna(False).astype(bool)
        f.loc[no_hist, CREDIT_HISTORY_FIELDS] = 0

    bad = ~f["employment_type"].isin(EMPLOYMENT_TYPES)
    if bad.any():
        raise ValueError(f"employment_type must be one of {EMPLOYMENT_TYPES}")
    if (f["asset_cost"] <= 0).any() or (f["loan_amount"] <= 0).any():
        raise ValueError("loan_amount and asset_cost must be above 0")

    out = pd.DataFrame(index=f.index)
    for c in MONEY_FIELDS:
        out[c] = f[c].astype(float).clip(lower=0)  # a negative balance is treated as 0
    out["ltv"] = (out["loan_amount"] / out["asset_cost"] * 100).round(2)
    out["self_employed"] = (f["employment_type"] == "Self-employed").astype(int)
    out["employment_not_stated"] = (f["employment_type"] == "Not stated").astype(int)
    for c in KYC_FIELDS:
        out[c] = f[c].astype(bool).astype(int)
    for c in COUNT_FIELDS + MONTH_FIELDS:
        out[c] = f[c].astype(float).clip(lower=0)
    return out[MODEL_COLUMNS]


def form_to_features(form: dict) -> pd.DataFrame:
    """One applicant's form (dict) -> one-row model input frame."""
    return to_model_frame(pd.DataFrame([form]))


def _months(text: pd.Series) -> pd.Series:
    parts = text.str.extract(r"(\d+)yrs (\d+)mon").astype(int)
    return parts[0] * 12 + parts[1]


def lt_to_forms(df: pd.DataFrame) -> pd.DataFrame:
    """Map raw L&T train.csv rows to form fields (training only)."""
    emp = df["Employment.Type"].map({"Salaried": "Salaried", "Self employed": "Self-employed"})
    score = df["PERFORM_CNS.SCORE"].astype(float)
    return pd.DataFrame({
        "loan_amount": df["disbursed_amount"],
        "asset_cost": df["asset_cost"],
        "employment_type": emp.fillna("Not stated"),
        "aadhaar": df["Aadhar_flag"], "pan": df["PAN_flag"], "voter_id": df["VoterID_flag"],
        "driving_licence": df["Driving_flag"], "passport": df["Passport_flag"],
        # 0 = no bureau history, 11-18 = "not scored"; both mean no usable score
        "bureau_score": score.where(score >= 300, np.nan),
        "pri_total_loans": df["PRI.NO.OF.ACCTS"], "pri_active_loans": df["PRI.ACTIVE.ACCTS"],
        "pri_overdue_loans": df["PRI.OVERDUE.ACCTS"], "pri_outstanding": df["PRI.CURRENT.BALANCE"],
        "pri_sanctioned": df["PRI.SANCTIONED.AMOUNT"], "pri_disbursed": df["PRI.DISBURSED.AMOUNT"],
        "pri_emi": df["PRIMARY.INSTAL.AMT"],
        "sec_total_loans": df["SEC.NO.OF.ACCTS"], "sec_active_loans": df["SEC.ACTIVE.ACCTS"],
        "sec_overdue_loans": df["SEC.OVERDUE.ACCTS"], "sec_outstanding": df["SEC.CURRENT.BALANCE"],
        "sec_sanctioned": df["SEC.SANCTIONED.AMOUNT"], "sec_disbursed": df["SEC.DISBURSED.AMOUNT"],
        "sec_emi": df["SEC.INSTAL.AMT"],
        "new_loans_6m": df["NEW.ACCTS.IN.LAST.SIX.MONTHS"],
        "missed_payment_loans_6m": df["DELINQUENT.ACCTS.IN.LAST.SIX.MONTHS"],
        "avg_loan_age_months": _months(df["AVERAGE.ACCT.AGE"]),
        "credit_history_months": _months(df["CREDIT.HISTORY.LENGTH"]),
        "enquiries": df["NO.OF_INQUIRIES"],
    })


def lt_audit(df: pd.DataFrame) -> pd.DataFrame:
    """Audit-only fields from L&T rows: age at disbursal and state id (never model inputs)."""
    dob = pd.to_datetime(df["Date.of.Birth"], format="%d-%m-%y")
    # two-digit years: anything after 2018 (the disbursal year) is really 19xx
    dob = dob.where(dob.dt.year <= 2000, dob - pd.DateOffset(years=100))
    disb = pd.to_datetime(df["DisbursalDate"], format="%d-%m-%y")
    age = ((disb - dob).dt.days / 365.25).astype(int)
    return pd.DataFrame({"age": age, "state_id": df["State_ID"]})
