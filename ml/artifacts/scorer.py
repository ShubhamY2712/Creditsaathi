"""Score one applicant the way the CreditSaathi prototype does.

Loads the model files in this folder and returns, for one applicant form:
the Traditional decision, the CreditSaathi decision, and a plain-language
"why" note for each. For self-employed applicants it also returns the two
transfer-learning decisions (self-employed-only model and transfer model).

All thresholds, the bureau cut-off and the model version come from
config.json; nothing is set here.
"""
import json
from pathlib import Path

import numpy as np
import xgboost as xgb

from preprocess import MODEL_COLUMNS, form_to_features

HERE = Path(__file__).resolve().parent
MODEL_FILES = {"main": "model.json", "se_only": "model_se_only.json", "transfer": "model_transfer.json"}


def pd_to_score(p):
    """Probability of default -> CreditSaathi score (300 to 900)."""
    return np.rint(300 + 600 * (1 - np.asarray(p, dtype=float))).astype(int)


def traditional_decision(bureau_score, employment_type, pan, cutoff):
    """Traditional rule. Works on scalars or arrays. Missing score = NaN/None.

    Approve if bureau score >= cutoff; with no score, approve only if salaried and PAN given.
    """
    s = np.asarray(bureau_score, dtype=float)
    has_score = ~np.isnan(s)
    no_score_ok = (np.asarray(employment_type) == "Salaried") & np.asarray(pan, dtype=bool)
    return np.where(has_score, np.nan_to_num(s) >= cutoff, no_score_ok)


def traditional_note(bureau_score, employment_type, pan, cutoff):
    if bureau_score is not None and not np.isnan(bureau_score):
        s = int(bureau_score)
        if s >= cutoff:
            return f"Approved: bureau score {s} is at or above the cut-off of {cutoff}."
        return f"Declined: bureau score {s} is below the cut-off of {cutoff}."
    if employment_type == "Salaried" and pan:
        return "Approved: no bureau score, but the rule approves salaried applicants who give a PAN."
    reasons = [r for r, bad in (("not salaried", employment_type != "Salaried"),
                                ("no PAN given", not pan)) if bad]
    return ("Declined: no bureau score, and the rule approves applicants without a score only if "
            f"they are salaried with PAN ({' and '.join(reasons)}).")


class Scorer:
    def __init__(self, folder=HERE):
        folder = Path(folder)
        self.config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.reasons = json.loads((folder / "reason_codes.json").read_text(encoding="utf-8"))
        fields = json.loads((folder / "features.json").read_text(encoding="utf-8"))["fields"]
        self.typical = {f["name"]: f["typical_range"] for f in fields if "typical_range" in f}
        self.models = {}
        for key, name in MODEL_FILES.items():
            booster = xgb.Booster()
            booster.load_model(folder / name)
            self.models[key] = booster

    def _model_result(self, key, X, form):
        booster = self.models[key]
        dm = xgb.DMatrix(X[MODEL_COLUMNS], feature_names=MODEL_COLUMNS)
        p = float(booster.predict(dm)[0])
        contribs = booster.predict(dm, pred_contribs=True)[0][:-1]  # last column = bias
        cfg = self.config["models"][key]
        score = int(pd_to_score(p))
        approved = score >= cfg["score_cutoff"]  # decided on the shown score, so decision and score always agree
        return {"pd": round(p, 4), "score": score, "approved": bool(approved),
                "why": self._why_note(contribs, X.iloc[0], form, score, approved, cfg["score_cutoff"])}

    def _why_note(self, contribs, x, form, score, approved, score_cutoff):
        # Contributions are on the default-risk scale: negative = raised the score.
        merged = {}
        for col, c in zip(MODEL_COLUMNS, contribs):
            key = self.reasons["column_to_reason"][col]
            merged[key] = merged.get(key, 0.0) + float(c)
        n_up, n_down = self.config["why_note"]["top_raised"], self.config["why_note"]["top_lowered"]
        min_abs = self.config["why_note"]["min_abs_contribution"]
        raised = sorted([k for k, c in merged.items() if c < -min_abs], key=lambda k: merged[k])[:n_up]
        lowered = sorted([k for k, c in merged.items() if c > min_abs], key=lambda k: -merged[k])[:n_down]
        up = [self._sentence(k, "raises", x, form) for k in raised]
        down = [self._sentence(k, "lowers", x, form) for k in lowered]
        line = (f"Approved: score {score} is at or above the approval line of {score_cutoff}."
                if approved else f"Declined: score {score} is below the approval line of {score_cutoff}.")
        return {"summary": line, "raised_score": up, "lowered_score": down,
                "text": " ".join([line]
                                 + ([f"What raised the score: {'; '.join(up)}."] if up else [])
                                 + ([f"What lowered it: {'; '.join(down)}."] if down else []))}

    def _sentence(self, key, direction, x, form):
        r = self.reasons["reasons"][key]
        value = x[r["value_from"]] if r["value_from"] in x.index else form.get(r["value_from"])
        if value == 0 and f"{direction}_zero" in r:
            return r[f"{direction}_zero"]
        return r[direction].format(value=_fmt(value, r["format"]))

    def score(self, form: dict) -> dict:
        """Full result for one applicant form (see features.json for the fields)."""
        X = form_to_features(form)
        trad_cfg = self.config["traditional_rule"]
        bureau = form.get("bureau_score")
        bureau = None if form.get("no_credit_history") else bureau
        bureau_f = np.nan if bureau is None else float(bureau)
        trad = bool(traditional_decision(bureau_f, form["employment_type"], form["pan"], trad_cfg["bureau_cutoff"]))
        result = {
            "model_version": self.config["model_version"],
            "traditional": {"approved": trad, "why": traditional_note(
                bureau_f, form["employment_type"], bool(form["pan"]), trad_cfg["bureau_cutoff"])},
            "creditsaathi": self._model_result("main", X, form),
            "transfer": None,
            "warnings": [f"{name.replace('_', ' ')} {_inr(form[name])} is outside the range the model learned from "
                         f"({_inr(lo)} to {_inr(hi)}), so treat this score with care."
                         for name, (lo, hi) in self.typical.items() if not lo <= form[name] <= hi],
        }
        if form["employment_type"] == "Self-employed":
            result["transfer"] = {"se_only": self._model_result("se_only", X, form),
                                  "with_transfer": self._model_result("transfer", X, form)}
        return result


def _fmt(value, kind):
    if kind == "inr":
        return _inr(value)
    if kind == "pct":
        return f"{float(value):.1f}%"
    if kind == "count":
        return str(int(value))
    if kind == "months":
        m = int(value)
        return f"{m // 12} yr {m % 12} mo" if m >= 12 else f"{m} mo"
    return str(value)


def _inr(value):
    """Indian digit grouping: 480000 -> ₹4,80,000."""
    n = int(round(float(value)))
    s, sign = str(abs(n)), "-" if n < 0 else ""
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    return f"{sign}₹{s}"
