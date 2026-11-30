"""Overview, fairness and transfer totals, computed only from saved applicants (README 6.5)."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session
from ..groups import GROUPS, OPTIONAL, group_keys
from ..models import Applicant

router = APIRouter(tags=["summaries"])


def _all(session):
    return session.exec(select(Applicant).order_by(Applicant.id)).all()


@router.get("/overview")
def overview(session: Session = Depends(get_session)):
    rows = _all(session)
    nch = [a for a in rows if a.inputs.get("no_credit_history")]
    extra = [a.id for a in rows if a.cs_decision and not a.trad_decision]
    return {
        "total": len(rows),
        "approved": {"traditional": sum(a.trad_decision for a in rows),
                     "creditsaathi": sum(a.cs_decision for a in rows)},
        "no_credit_history": {"total": len(nch), "traditional": sum(a.trad_decision for a in nch),
                              "creditsaathi": sum(a.cs_decision for a in nch)},
        "cs_approved_trad_declined": {"count": len(extra), "ids": extra},
    }


@router.get("/fairness")
def fairness(session: Session = Depends(get_session)):
    rows = _all(session)
    members = {key: [] for key, _ in GROUPS}
    for a in rows:
        for key in group_keys(a.inputs, a.audit):
            members[key].append(a)
    out = []
    for key, label in GROUPS:
        m = members[key]
        if key in OPTIONAL and not m:
            continue
        out.append({"key": key, "label": label, "count": len(m),
                    "traditional_approved": sum(a.trad_decision for a in m),
                    "creditsaathi_approved": sum(a.cs_decision for a in m),
                    "ids": [a.id for a in m]})
    return {"total": len(rows), "groups": out}


def _brief(r):
    return {"score": r["score"], "approved": r["approved"], "why": r["why"]}


@router.get("/transfer")
def transfer(session: Session = Depends(get_session)):
    rows = [a for a in _all(session) if a.transfer]
    items = [{"id": a.id, "name_tag": a.name_tag,
              "traditional": {"approved": a.trad_decision, "why": a.trad_why},
              "se_only": _brief(a.transfer["se_only"]),
              "with_transfer": _brief(a.transfer["with_transfer"])} for a in rows]
    return {"rows": items,
            "totals": {"n": len(items),
                       "traditional": sum(i["traditional"]["approved"] for i in items),
                       "se_only": sum(i["se_only"]["approved"] for i in items),
                       "with_transfer": sum(i["with_transfer"]["approved"] for i in items),
                       # the model scores alone, before co-applicant, guarantor and cash-flow routes and bank checks
                       "se_only_model": sum(a.transfer["se_only"].get("model_approved", a.transfer["se_only"]["approved"]) for a in rows),
                       "with_transfer_model": sum(a.transfer["with_transfer"].get("model_approved", a.transfer["with_transfer"]["approved"]) for a in rows)}}
