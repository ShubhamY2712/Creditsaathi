"""Create, list, read, edit and delete applicants (README 6.3)."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session, col, select

from ..db import get_session
from ..groups import LABELS, age_on, group_keys
from ..models import Applicant, now
from ..schemas import AUDIT_FIELDS, ApplicantIn, ApplicantOut
from ..application import apply_policy, loan_figures, model_form, person_model_form, price
from ..explain import explain
from ..scoring import scorer

router = APIRouter(prefix="/applicants", tags=["applicants"])


def _scored_fields(body: ApplicantIn) -> dict:
    """Score the application and return every column to store."""
    form = body.model_dump(mode="json")
    # The lender sets the rate from the loan type, the security and the credit report.
    form["interest_rate"] = price(form["loan_type"], form["collateral_type"], form["bureau_score"],
                                  form.get("co_bureau_score"))
    result = scorer.score(model_form(form))
    co_result = scorer.score(person_model_form(form, "co_")) if form["has_co_applicant"] else None
    g_result = scorer.score(person_model_form(form, "g_")) if form["has_guarantor"] else None
    trad, cs, transfer, _ = apply_policy(form, result, co_result, g_result)
    return {
        "name_tag": body.name_tag,
        "inputs": {k: v for k, v in form.items() if k not in AUDIT_FIELDS and k != "name_tag"},
        "audit": {k: form[k] for k in AUDIT_FIELDS},
        "cs_pd": cs["pd"], "cs_score": cs["score"], "cs_decision": cs["approved"], "cs_why": cs["why"],
        "trad_decision": trad["approved"], "trad_why": trad["why"],
        "transfer": transfer, "warnings": result["warnings"],
        "model_name": result["model_name"], "model_version": result["model_version"],
    }


def _explain(a: Applicant, fig):
    try:
        return explain({**a.inputs, **a.audit}, fig, a.trad_decision, a.trad_why,
                       {"score": a.cs_score, "approved": a.cs_decision, "why": a.cs_why})
    except (KeyError, TypeError):  # rows saved before the current form
        return {"traditional": {"reasons": [], "improve": []}, "creditsaathi": {"reasons": [], "improve": []}}


def to_out(a: Applicant) -> ApplicantOut:
    fig = loan_figures(a.inputs)
    return ApplicantOut(
        id=a.id, name_tag=a.name_tag, inputs=a.inputs, audit=a.audit,
        age=age_on(a.audit["date_of_birth"]),
        groups=[LABELS[k] for k in group_keys(a.inputs, a.audit)],
        loan=fig, explain=_explain(a, fig),
        model_name=a.model_name, model_version=a.model_version,
        traditional={"approved": a.trad_decision, "why": a.trad_why},
        creditsaathi={"pd": a.cs_pd, "score": a.cs_score, "approved": a.cs_decision, "why": a.cs_why},
        transfer=a.transfer, created_at=a.created_at, updated_at=a.updated_at,
    )


def _get(session, applicant_id) -> Applicant:
    row = session.get(Applicant, applicant_id)
    if row is None:
        raise HTTPException(404, "No applicant with this id.")
    return row


@router.post("", response_model=ApplicantOut, status_code=201)
def create(body: ApplicantIn, session: Session = Depends(get_session)):
    row = Applicant(**_scored_fields(body))
    session.add(row)
    session.commit()
    session.refresh(row)
    return to_out(row)


@router.get("", response_model=list[ApplicantOut])
def list_all(search: str = "", session: Session = Depends(get_session)):
    q = select(Applicant).order_by(col(Applicant.created_at).desc(), col(Applicant.id).desc())
    if search.strip():
        q = q.where(col(Applicant.name_tag).ilike(f"%{search.strip()}%"))
    return [to_out(a) for a in session.exec(q).all()]


@router.get("/{applicant_id}", response_model=ApplicantOut)
def read(applicant_id: int, session: Session = Depends(get_session)):
    return to_out(_get(session, applicant_id))


@router.put("/{applicant_id}", response_model=ApplicantOut)
def update(applicant_id: int, body: ApplicantIn, session: Session = Depends(get_session)):
    row = _get(session, applicant_id)
    for key, value in _scored_fields(body).items():
        setattr(row, key, value)
    row.updated_at = now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return to_out(row)


@router.delete("/{applicant_id}", status_code=204)
def delete(applicant_id: int, session: Session = Depends(get_session)):
    session.delete(_get(session, applicant_id))
    session.commit()
    return Response(status_code=204)
