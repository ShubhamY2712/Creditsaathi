"""Request and response models. Limits come from ml/artifacts/features.json."""
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .scoring import FIELD_LIMITS

AUDIT_FIELDS = ("date_of_birth", "state", "gender", "homemaker")


def _lim(name):
    lo, hi = FIELD_LIMITS[name]
    return Field(ge=lo, le=hi)


class ApplicantIn(BaseModel):
    # Step 1 (date of birth, state, gender, homemaker: fairness audit only)
    name_tag: str = Field(min_length=1, max_length=80)
    date_of_birth: date
    state: str
    gender: Literal["Woman", "Man", "Other", "Prefer not to say"]
    homemaker: bool = False
    employment_type: Literal["Salaried", "Self-employed", "Not stated"]
    # Step 2 (LTV is calculated here, never sent)
    loan_amount: float = _lim("loan_amount")
    asset_cost: float = _lim("asset_cost")
    # Step 3
    aadhaar: bool
    pan: bool
    voter_id: bool
    driving_licence: bool
    passport: bool
    # Step 4
    no_credit_history: bool = False
    bureau_score: Optional[int] = _lim("bureau_score")
    pri_total_loans: int = _lim("pri_total_loans")
    pri_active_loans: int = _lim("pri_active_loans")
    pri_overdue_loans: int = _lim("pri_overdue_loans")
    pri_outstanding: float = _lim("pri_outstanding")
    pri_sanctioned: float = _lim("pri_sanctioned")
    pri_disbursed: float = _lim("pri_disbursed")
    pri_emi: float = _lim("pri_emi")
    sec_total_loans: int = _lim("sec_total_loans")
    sec_active_loans: int = _lim("sec_active_loans")
    sec_overdue_loans: int = _lim("sec_overdue_loans")
    sec_outstanding: float = _lim("sec_outstanding")
    sec_sanctioned: float = _lim("sec_sanctioned")
    sec_disbursed: float = _lim("sec_disbursed")
    sec_emi: float = _lim("sec_emi")
    new_loans_6m: int = _lim("new_loans_6m")
    missed_payment_loans_6m: int = _lim("missed_payment_loans_6m")
    avg_loan_age_months: int = _lim("avg_loan_age_months")
    credit_history_months: int = _lim("credit_history_months")
    enquiries: int = _lim("enquiries")

    @field_validator("name_tag", "state")
    @classmethod
    def _strip(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("cannot be empty")
        return v

    @model_validator(mode="after")
    def _loan_within_price(self):
        if self.loan_amount > self.asset_cost:
            raise ValueError("The loan can't be more than the vehicle cost")
        return self

    @field_validator("date_of_birth")
    @classmethod
    def _past(cls, v):
        if v >= date.today():
            raise ValueError("must be in the past")
        return v


class ScoreOut(BaseModel):
    pd: float
    score: int
    approved: bool
    why: dict


class TraditionalOut(BaseModel):
    approved: bool
    why: str


class ApplicantOut(BaseModel):
    id: int
    name_tag: str
    inputs: dict
    audit: dict
    age: int
    groups: list[str]
    model_name: str
    model_version: str
    traditional: TraditionalOut
    creditsaathi: ScoreOut
    transfer: Optional[dict]
    warnings: list
    created_at: datetime
    updated_at: datetime
