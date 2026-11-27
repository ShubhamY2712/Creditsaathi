"""Evaluate the saved CreditSaathi models on the untouched test split.

Run from the repo root after train.py:  python ml/evaluate.py --data data/train.csv
Writes ml/reports/metrics.json (all numbers used in the model card).
"""
import argparse
import json

import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve

import train
from preprocess import MODEL_COLUMNS
from scorer import pd_to_score, traditional_decision

ROBUSTNESS_SEEDS = [0, 1, 2, 3, 4]


def ks(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def auc_block(y, p, mask_no_score):
    out = {"all": roc_auc_score(y, p), "ks": ks(y, p)}
    for name, m in (("no_bureau_score", mask_no_score), ("with_bureau_score", ~mask_no_score)):
        out[name] = roc_auc_score(y[m], p[m])
    return {k: round(float(v), 4) for k, v in out.items()}


def approval_block(approved, y, groups):
    """Approval rate, default rate among approved, share of repayers approved, per group."""
    def stats(m):
        a, yy = approved[m], y[m]
        return {"n": int(m.sum()), "approved": int(a.sum()), "approval_rate": round(float(a.mean()), 4),
                "default_rate_among_approved": round(float(yy[a].mean()), 4) if a.any() else None,
                "repayers_approved": round(float(a[yy == 0].mean()), 4)}
    return {name: stats(m) for name, m in groups.items()}


def gap(block, a, b):
    """Equal-opportunity gap: repayers approved in group a minus group b."""
    return round(block[a]["repayers_approved"] - block[b]["repayers_approved"], 4)


def main(data_path):
    forms, X, y, audit = train.load(data_path)
    cfg = json.loads((train.ART / "config.json").read_text(encoding="utf-8"))
    cut = cfg["traditional_rule"]["bureau_cutoff"]
    tr, va, te = train.split_index(forms, y, train.SPLIT_SEED)
    emp = forms["employment_type"].to_numpy()
    score = forms["bureau_score"].to_numpy()
    no_score = np.isnan(score)
    m = {}

    boosters = {}
    for key in ("main", "se_only", "transfer"):
        boosters[key] = train.xgb.Booster()
        boosters[key].load_model(train.ART / cfg["models"][key]["file"])

    Xte, yte = X.iloc[te], y[te]
    p_main = train.predict(boosters["main"], Xte)

    # 1. Accuracy
    unconstrained = train.fit(cfg["models"]["main"]["params"], X.iloc[tr], y[tr], X.iloc[va], y[va],
                              seed=train.SPLIT_SEED, monotone=False)
    bureau_only = np.nan_to_num(score[te], nan=0.0)  # higher score = safer, so negate for risk
    m["accuracy_test"] = {
        "bureau_score_only": auc_block(yte, -bureau_only, no_score[te]),
        "creditsaathi": auc_block(yte, p_main, no_score[te]),
        "creditsaathi_without_monotone_rules": auc_block(yte, train.predict(unconstrained, Xte), no_score[te]),
    }

    # 2. Robustness: same settings, 5 different random splits
    aucs = []
    for s in ROBUSTNESS_SEEDS:
        a, b, c = train.split_index(forms, y, s)
        bst = train.fit(cfg["models"]["main"]["params"], X.iloc[a], y[a], X.iloc[b], y[b], seed=s)
        aucs.append(roc_auc_score(y[c], train.predict(bst, X.iloc[c])))
    m["robustness_5_splits"] = {"test_auc": [round(v, 4) for v in aucs],
                                "mean": round(float(np.mean(aucs)), 4), "sd": round(float(np.std(aucs, ddof=1)), 4)}

    # 3. Traditional vs CreditSaathi at equal risk (test set)
    trad = traditional_decision(score[te], emp[te], forms["pan"].to_numpy()[te], cut).astype(bool)
    cs = pd_to_score(p_main) >= cfg["models"]["main"]["score_cutoff"]
    age = audit["age"].to_numpy()[te]
    groups = {"all": np.ones(len(te), bool), "no_bureau_score": no_score[te], "with_bureau_score": ~no_score[te],
              "salaried": emp[te] == "Salaried", "self_employed": emp[te] == "Self-employed",
              "under_30": age < 30, "age_30_plus": age >= 30}
    tb, cb = approval_block(trad, yte, groups), approval_block(cs, yte, groups)
    m["equal_risk_test"] = {
        "traditional": tb, "creditsaathi": cb,
        "fairness_gaps_repayers_approved": {
            "traditional": {"under_30_minus_30_plus": gap(tb, "under_30", "age_30_plus"),
                            "self_employed_minus_salaried": gap(tb, "self_employed", "salaried")},
            "creditsaathi": {"under_30_minus_30_plus": gap(cb, "under_30", "age_30_plus"),
                             "self_employed_minus_salaried": gap(cb, "self_employed", "salaried")}},
        "both_decisions": {"cs_approves_trad_declines": int((cs & ~trad).sum()),
                           "trad_approves_cs_declines": int((~cs & trad).sum())},
    }

    # 4. Transfer learning on self-employed test applicants
    se_te = te[emp[te] == "Self-employed"]
    yse, Xse = y[se_te], X.iloc[se_te]
    p_se, p_tf = train.predict(boosters["se_only"], Xse), train.predict(boosters["transfer"], Xse)
    trad_se = traditional_decision(score[se_te], emp[se_te], forms["pan"].to_numpy()[se_te], cut).astype(bool)
    se_all = {"all": np.ones(len(se_te), bool)}
    m["transfer_test_self_employed"] = {
        "n": int(len(se_te)),
        "auc": {"se_only_500": round(roc_auc_score(yse, p_se), 4),
                "transfer": round(roc_auc_score(yse, p_tf), 4),
                "main_model_all_data": round(roc_auc_score(yse, train.predict(boosters["main"], Xse)), 4)},
        "traditional": approval_block(trad_se, yse, se_all)["all"],
        "se_only_500": approval_block(pd_to_score(p_se) >= cfg["models"]["se_only"]["score_cutoff"], yse, se_all)["all"],
        "transfer": approval_block(pd_to_score(p_tf) >= cfg["models"]["transfer"]["score_cutoff"], yse, se_all)["all"],
    }
    # same comparison with 5 different 500-record samples
    se_tr = tr[emp[tr] == "Self-employed"]
    sal_tr, sal_va = tr[emp[tr] == "Salaried"], va[emp[va] == "Salaried"]
    gains = []
    for s in ROBUSTNESS_SEEDS:
        sample = np.random.default_rng(100 + s).choice(se_tr, size=train.SE_SAMPLE_SIZE, replace=False)
        b_se, _, _ = train.fit_small(X.iloc[sample], y[sample], seed=s)
        pooled = np.concatenate([sal_tr, sample])
        b_tf = train.fit(cfg["models"]["transfer"]["params"], X.iloc[pooled], y[pooled],
                         X.iloc[sal_va], y[sal_va], seed=s)
        gains.append((roc_auc_score(yse, train.predict(b_se, Xse)), roc_auc_score(yse, train.predict(b_tf, Xse))))
    g = np.array(gains)
    m["transfer_robustness_5_samples"] = {
        "se_only_auc": [round(v, 4) for v in g[:, 0]], "transfer_auc": [round(v, 4) for v in g[:, 1]],
        "mean_gain": round(float((g[:, 1] - g[:, 0]).mean()), 4),
        "samples_where_transfer_wins": int((g[:, 1] > g[:, 0]).sum())}

    # 5. What drives the score (share of mean |contribution| on the test set)
    contribs = boosters["main"].predict(train.dmat(Xte), pred_contribs=True)[:, :-1]
    share = np.abs(contribs).mean(0)
    share = share / share.sum()
    m["influence_share"] = {c: round(float(v), 4) for c, v in sorted(zip(MODEL_COLUMNS, share), key=lambda t: -t[1])}

    m["data"] = {"rows": int(len(y)), "default_rate": round(float(y.mean()), 4),
                 "no_usable_bureau_score": round(float(no_score.mean()), 4),
                 "employment": {k: int(v) for k, v in zip(*np.unique(emp, return_counts=True))}}
    out = train.ML / "reports" / "metrics.json"
    out.write_text(json.dumps(m, indent=2), encoding="utf-8")
    print(json.dumps(m, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/train.csv")
    main(ap.parse_args().data)
