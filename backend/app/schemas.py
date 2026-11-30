"""Request and response models for a loan application."""
import re
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .application import (
    C, CO_HISTORY, CO_RELATIONS, EMPLOYMENT, G_HISTORY, GUARANTOR_RELATIONS, HOME_INCOME, LOAN_TYPES, RECEIVED_VIA,
    edu_max_loan, guarantor_needed, max_ltv, max_tenure,
)

AUDIT_FIELDS = ("date_of_birth", "state", "gender", "homemaker", "marital_status", "dependents", "city_tier")
PAN_RE = re.compile(r"^[A-Z]{3}[ABCFGHLJPTK][A-Z]\d{4}[A-Z]$")  # 4th letter = holder type (P = person)

LoanType = Literal[tuple(LOAN_TYPES)]  # type: ignore[valid-type]
Employment = Literal[tuple(EMPLOYMENT)]  # type: ignore[valid-type]

Count = Field(default=0, ge=0, le=100)
Money = Field(default=0, ge=0, le=100_000_000)


class ApplicantIn(BaseModel):
    # Step 1: applicant and income (date of birth, state, gender, homemaker: fairness audit only)
    name_tag: str = Field(min_length=1, max_length=80)
    date_of_birth: date
    state: str
    gender: Literal["Woman", "Man", "Other", "Prefer not to say"]
    homemaker: bool = False
    marital_status: Literal["Single", "Married", "Divorced", "Widowed"]
    dependents: int = Field(ge=0, le=15)
    city_tier: Literal["Tier 1", "Tier 2", "Tier 3"]
    employment_type: Employment
    employer_or_business: str = Field(default="", max_length=120)
    years_in_work: int = Field(ge=0, le=60)
    monthly_income: float = Field(ge=0, le=10_000_000)
    # Homemakers who earn: source of the income and how it arrives
    home_income_source: Optional[str] = None
    income_received_via: Optional[str] = None
    # Farmers (land records, as banks ask for crop loans and Kisan Credit Cards)
    farm_land_acres: Optional[float] = Field(default=None, ge=0, le=10_000)
    farm_land_ownership: Optional[Literal["Owned", "Leased", "Owned and leased"]] = None
    farm_activity: str = Field(default="", max_length=120)
    has_kcc: bool = False

    # Co-applicant or guarantor (needed for students and education loans)
    has_co_applicant: bool = False
    co_name: str = Field(default="", max_length=80)
    co_relation: str = ""
    co_occupation: str = ""
    co_monthly_income: float = Field(default=0, ge=0, le=10_000_000)
    co_existing_emi: float = Field(default=0, ge=0, le=10_000_000)
    co_bureau_score: Optional[int] = Field(default=None, ge=300, le=900)
    # Co-applicant's KYC and credit report: the model scores them as a borrower too
    co_pan: bool = False
    co_aadhaar: bool = False
    co_no_credit_history: bool = False
    co_total_loans: int = Count
    co_active_loans: int = Count
    co_overdue_loans: int = Count
    co_outstanding: float = Money
    co_sanctioned: float = Money
    co_disbursed: float = Money
    co_new_loans_6m: int = Count
    co_missed_payment_loans_6m: int = Count
    co_late_30_12m: int = Count
    co_late_90_24m: int = Count
    co_written_off_settled: int = Count
    co_avg_loan_age_months: int = Field(default=0, ge=0, le=600)
    co_credit_history_months: int = Field(default=0, ge=0, le=900)
    co_enquiries: int = Count

    # Guarantor: pays only if the borrower defaults. Income not added to eligibility; credit report checked.
    has_guarantor: bool = False
    g_name: str = Field(default="", max_length=80)
    g_relation: str = ""
    g_occupation: str = ""
    g_monthly_income: float = Field(default=0, ge=0, le=10_000_000)
    g_existing_emi: float = Field(default=0, ge=0, le=10_000_000)
    g_bureau_score: Optional[int] = Field(default=None, ge=300, le=900)
    g_pan: bool = False
    g_aadhaar: bool = False
    g_no_credit_history: bool = False
    g_total_loans: int = Count
    g_active_loans: int = Count
    g_overdue_loans: int = Count
    g_outstanding: float = Money
    g_sanctioned: float = Money
    g_disbursed: float = Money
    g_new_loans_6m: int = Count
    g_missed_payment_loans_6m: int = Count
    g_late_30_12m: int = Count
    g_late_90_24m: int = Count
    g_written_off_settled: int = Count
    g_avg_loan_age_months: int = Field(default=0, ge=0, le=600)
    g_credit_history_months: int = Field(default=0, ge=0, le=900)
    g_enquiries: int = Count

    # Step 2: loan
    loan_type: LoanType
    loan_purpose: str = Field(default="", max_length=160)
    loan_amount: float = Field(ge=5_000, le=50_000_000)
    collateral_type: str = "none"
    asset_value: Optional[float] = Field(default=None, gt=0, le=200_000_000)
    tenure_months: int = Field(ge=3, le=360)

    # Education loans (IBA model scheme)
    edu_course: str = Field(default="", max_length=120)
    edu_institute: str = Field(default="", max_length=160)
    edu_location: Optional[Literal["India", "Abroad"]] = None
    edu_course_months: int = Field(default=0, ge=0, le=72)
    edu_total_cost: float = Field(default=0, ge=0, le=100_000_000)
    edu_scholarship: float = Field(default=0, ge=0, le=100_000_000)
    edu_admission_letter: bool = False

    # Business details, for business owners and professionals (read from bank statements and GST returns
    # shared through the Account Aggregator, with consent)
    biz_turnover: Optional[float] = Field(default=None, ge=0, le=10_000_000_000)
    biz_gst_registered: bool = False
    biz_gst_months_filed: int = Field(default=0, ge=0, le=12)
    biz_avg_balance: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    biz_bounces_6m: Optional[int] = Field(default=None, ge=0, le=100)

    # Step 3: KYC and income documents
    pan: bool
    pan_number: str = ""
    aadhaar: bool
    aadhaar_last4: str = ""
    voter_id: bool = False
    driving_licence: bool = False
    passport: bool = False
    salary_slips: bool = False
    form_16: bool = False
    itr: bool = False
    bank_statement: bool = False
    gst_or_udyam: bool = False
    rent_agreement: bool = False
    pension_order: bool = False
    land_record: bool = False
    kcc_passbook: bool = False
    payout_statement: bool = False

    # Step 4: credit report
    bureau_consent: bool
    no_credit_history: bool = False
    bureau_score: Optional[int] = Field(default=None, ge=300, le=900)
    pri_total_loans: int = Count
    pri_active_loans: int = Count
    pri_overdue_loans: int = Count
    pri_outstanding: float = Money
    pri_sanctioned: float = Money
    pri_disbursed: float = Money
    pri_emi: float = Money
    amount_overdue: float = Money
    sec_total_loans: int = Count
    sec_active_loans: int = Count
    sec_overdue_loans: int = Count
    sec_outstanding: float = Money
    sec_sanctioned: float = Money
    sec_disbursed: float = Money
    sec_emi: float = Money
    new_loans_6m: int = Count
    missed_payment_loans_6m: int = Count
    late_30_12m: int = Count
    late_90_24m: int = Count
    written_off_settled: int = Count
    card_utilisation: Optional[float] = Field(default=None, ge=0, le=100)
    avg_loan_age_months: int = Field(default=0, ge=0, le=600)
    credit_history_months: int = Field(default=0, ge=0, le=900)
    enquiries: int = Count

    @field_validator("name_tag", "state")
    @classmethod
    def _strip(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("cannot be empty")
        return v

    @field_validator("pan_number")
    @classmethod
    def _pan(cls, v):
        return v.strip().upper()

    @field_validator("date_of_birth")
    @classmethod
    def _adult(cls, v):
        age = (date.today() - v).days / 365.25
        if not 18 <= age <= 100:
            raise ValueError("the applicant must be between 18 and 100 years old")
        return v

    @model_validator(mode="after")
    def _checks(self):
        if self.pan and not PAN_RE.match(self.pan_number):
            raise ValueError("PAN number must look like ABCPE1234F")
        if not self.pan:
            self.pan_number = ""
        if self.aadhaar and not re.fullmatch(r"\d{4}", self.aadhaar_last4.strip()):
            raise ValueError("Enter the last 4 digits of the Aadhaar number")
        if not self.aadhaar:
            self.aadhaar_last4 = ""
        if self.has_co_applicant:
            if not self.co_name.strip() or self.co_relation not in CO_RELATIONS or self.co_occupation not in EMPLOYMENT:
                raise ValueError("Give the co-applicant's name, relation and occupation")
            if self.co_no_credit_history:
                self.co_bureau_score = None
                for name in CO_HISTORY:
                    setattr(self, name, 0)
            elif self.co_active_loans > self.co_total_loans:
                raise ValueError("The co-applicant's open accounts can't be more than their total accounts")
        else:
            self.co_name, self.co_relation, self.co_occupation = "", "", ""
            self.co_monthly_income = self.co_existing_emi = 0
            self.co_bureau_score = None
            self.co_pan = self.co_aadhaar = self.co_no_credit_history = False
            for name in CO_HISTORY:
                setattr(self, name, 0)
        if self.has_guarantor:
            if not self.g_name.strip() or self.g_relation not in GUARANTOR_RELATIONS or self.g_occupation not in EMPLOYMENT:
                raise ValueError("Give the guarantor's name, relation and occupation")
            if self.g_no_credit_history:
                self.g_bureau_score = None
                for name in G_HISTORY:
                    setattr(self, name, 0)
            elif self.g_active_loans > self.g_total_loans:
                raise ValueError("The guarantor's open accounts can't be more than their total accounts")
        else:
            self.g_name, self.g_relation, self.g_occupation = "", "", ""
            self.g_monthly_income = self.g_existing_emi = 0
            self.g_bureau_score = None
            self.g_pan = self.g_aadhaar = self.g_no_credit_history = False
            for name in G_HISTORY:
                setattr(self, name, 0)
        if self.employment_type == "Farmer":
            if self.farm_land_acres is None or not self.farm_land_ownership or not self.farm_activity.strip():
                raise ValueError("Give the farm land (acres), whether it is owned or leased, and what is grown or reared")
        else:
            self.farm_land_acres, self.farm_land_ownership, self.farm_activity, self.has_kcc = None, None, "", False
        # A CIBIL report shows the sanctioned amount; where the disbursed amount isn't given, it is taken as sanctioned.
        for p in ("pri_", "sec_", "co_", "g_"):
            if not getattr(self, p + "disbursed") and getattr(self, p + "sanctioned"):
                setattr(self, p + "disbursed", getattr(self, p + "sanctioned"))
        if self.employment_type == "Homemaker" and self.monthly_income > 0:
            if self.home_income_source not in HOME_INCOME or self.income_received_via not in RECEIVED_VIA:
                raise ValueError("Say where the homemaker's income comes from and how it is received")
        elif self.employment_type == "Homemaker":
            self.home_income_source = self.income_received_via = None
        elif self.employment_type != "Homemaker":
            self.home_income_source = None
            if self.monthly_income > 0 and self.income_received_via not in RECEIVED_VIA:
                self.income_received_via = None
        if (self.employment_type == "Student" or self.loan_type == "Education loan") and not self.has_co_applicant:
            raise ValueError("Students and education loans need a co-applicant (usually a parent)")
        if self.monthly_income + self.co_monthly_income <= 0:
            raise ValueError("Enter a monthly income for the applicant or the co-applicant")
        if not self.bureau_consent:
            raise ValueError("The applicant must agree to a credit bureau check")
        product = LOAN_TYPES[self.loan_type]
        if self.collateral_type not in product["collateral"]:
            self.collateral_type = product["collateral"][0]
        free_up_to = product.get("collateral_free_up_to")
        if self.collateral_type == "none" and free_up_to and self.loan_amount > free_up_to:
            raise ValueError(f"{self.loan_type}s above Rs {free_up_to:,} need collateral")
        if self.collateral_type == "none":
            self.asset_value = None
        else:
            label = C[self.collateral_type][1].lower()
            if not self.asset_value:
                raise ValueError(f"Enter the {label}")
            cap = max_ltv(self.collateral_type, self.loan_amount)
            if self.loan_amount > self.asset_value * cap / 100:
                raise ValueError(f"Lenders give at most {cap}% of the {label} for this loan "
                                 f"(up to Rs {int(self.asset_value * cap / 100):,})")
        if self.loan_type == "Education loan":
            if not (self.edu_course.strip() and self.edu_institute.strip() and self.edu_location):
                raise ValueError("Give the course, the institute and where the study is")
            if not 6 <= self.edu_course_months <= 72:
                raise ValueError("Course length must be between 6 and 72 months")
            if self.edu_total_cost <= 0:
                raise ValueError("Enter the total cost of the course")
            top = edu_max_loan(self.edu_total_cost, self.edu_scholarship, self.edu_location, self.loan_amount)
            if self.loan_amount > top:
                raise ValueError(f"With the student's share (margin) the loan can be at most Rs {int(top):,}")
        else:
            self.edu_course = self.edu_institute = ""
            self.edu_location = None
            self.edu_course_months = 0
            self.edu_total_cost = self.edu_scholarship = 0
            self.edu_admission_letter = False
        if self.loan_type == "Business loan" and (self.biz_turnover is None or self.biz_avg_balance is None
                                                  or self.biz_bounces_6m is None):
            raise ValueError("Business loans need annual turnover, average bank balance and bounced payments")
        if not self.biz_gst_registered:
            self.biz_gst_months_filed = 0
        age = (date.today() - self.date_of_birth).days / 365.25
        lo = product["tenure"][0]
        hi = max_tenure(self.loan_type, EMPLOYMENT[self.employment_type], self.employment_type, age, self.collateral_type)
        if hi < lo:
            raise ValueError(f"At this age the {self.loan_type.lower()} can't be repaid before the age limit banks use")
        if not lo <= self.tenure_months <= hi:
            raise ValueError(f"Tenure must be between {lo} and {hi} months for this applicant")
        if self.no_credit_history:
            self.bureau_score = None
            for name in type(self).model_fields:
                if name.startswith(("pri_", "sec_")) or name in (
                        "new_loans_6m", "missed_payment_loans_6m", "late_30_12m", "late_90_24m",
                        "written_off_settled", "avg_loan_age_months", "credit_history_months", "enquiries"):
                    setattr(self, name, 0)
            self.card_utilisation = None
        elif self.pri_active_loans > self.pri_total_loans or self.sec_active_loans > self.sec_total_loans:
            raise ValueError("Open accounts can't be more than total accounts")
        why = guarantor_needed(self.model_dump())
        if why and not self.has_guarantor:
            raise ValueError(f"Banks ask for a guarantor here because {why}; add one")
        return self


class TraditionalOut(BaseModel):
    approved: bool
    why: str


class ScoreOut(BaseModel):
    pd: float
    score: int
    approved: bool
    why: dict


class ApplicantOut(BaseModel):
    id: int
    name_tag: str
    inputs: dict
    audit: dict
    age: int
    groups: list[str]
    loan: dict  # emi, total_emi, foir, ltv, secured
    explain: dict  # reasons and how to improve, for each system
    model_name: str
    model_version: str
    traditional: TraditionalOut
    creditsaathi: ScoreOut
    transfer: Optional[dict]
    created_at: datetime
    updated_at: datetime
