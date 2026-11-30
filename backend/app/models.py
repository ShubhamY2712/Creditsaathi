"""The one table: applicants (README 6.4)."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def now():
    return datetime.now(timezone.utc)


class Applicant(SQLModel, table=True):
    __tablename__ = "applicants"

    id: Optional[int] = Field(default=None, primary_key=True)
    name_tag: str = Field(index=True)
    inputs: dict = Field(sa_column=Column(JSON, nullable=False))
    audit: dict = Field(sa_column=Column(JSON, nullable=False))

    cs_pd: float
    cs_score: int
    cs_decision: bool
    cs_why: dict = Field(sa_column=Column(JSON, nullable=False))

    trad_decision: bool
    trad_why: str

    transfer: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))
    warnings: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))

    model_name: str
    model_version: str
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)
