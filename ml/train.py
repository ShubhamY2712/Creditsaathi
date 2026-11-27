"""Train the CreditSaathi models on real L&T data and write ml/artifacts/.

Run from the repo root:  python ml/train.py --data data/train.csv
Outputs: creditsaathi_risk_model_v1.0.json, creditsaathi_risk_model_v1.0_se_only.json, creditsaathi_risk_model_v1.0_transfer.json, config.json,
         ml/reports/tuning.json (Optuna trials)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
import xgboost as xgb
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

ML = Path(__file__).resolve().parent
ART = ML / "artifacts"
sys.path.insert(0, str(ART))
from preprocess import MODEL_COLUMNS, lt_audit, lt_to_forms, to_model_frame  # noqa: E402
from scorer import pd_to_score, traditional_decision  # noqa: E402

MODEL_NAME = "CreditSaathi Risk Model v1.0"
MODEL_VERSION = "1.0"
FILE_STEM = "creditsaathi_risk_model_v1.0"
SPLIT_SEED = 42
BUREAU_CUTOFF = 700        # common minimum CIBIL score Indian banks state for car loans
SE_SAMPLE_SIZE = 500       # "small set" of self-employed records for the transfer screen
N_TRIALS = 60

# +1: higher value can only raise default risk (lower the score); -1: can only lower it.
MONOTONE = {
    "ltv": 1, "pri_overdue_loans": 1, "sec_overdue_loans": 1,
    "missed_payment_loans_6m": 1, "enquiries": 1,
    "credit_history_months": -1, "avg_loan_age_months": -1,
    # giving a KYC document can never count against the applicant
    "aadhaar": -1, "pan": -1, "voter_id": -1, "driving_licence": -1, "passport": -1,
}
BASE_PARAMS = {"objective": "binary:logistic", "eval_metric": "auc", "tree_method": "hist",
               "nthread": 2, "monotone_constraints": MONOTONE}


def load(path):
    raw = pd.read_csv(path)
    forms = lt_to_forms(raw)
    return forms, to_model_frame(forms), raw["loan_default"].to_numpy(), lt_audit(raw)


def split_index(forms, y, seed):
    """70/15/15 train/validation/test, stratified by employment type and outcome."""
    strat = forms["employment_type"].astype(str) + "_" + y.astype(str)
    idx = np.arange(len(y))
    tr, rest = train_test_split(idx, test_size=0.30, stratify=strat, random_state=seed)
    va, te = train_test_split(rest, test_size=0.50, stratify=strat.iloc[rest], random_state=seed)
    return tr, va, te


def dmat(X, y=None):
    return xgb.DMatrix(X[MODEL_COLUMNS], label=y, feature_names=MODEL_COLUMNS)


def fit(params, Xtr, ytr, Xes, yes, seed, rounds=3000, monotone=True):
    p = {**BASE_PARAMS, **params, "seed": seed}
    if not monotone:
        p.pop("monotone_constraints")
    bst = xgb.train(p, dmat(Xtr, ytr), num_boost_round=rounds, evals=[(dmat(Xes, yes), "val")],
                    early_stopping_rounds=100, verbose_eval=False)
    # keep only the best trees so the saved file predicts exactly like the evaluated model
    return bst[: bst.best_iteration + 1]


def predict(bst, X):
    return bst.predict(dmat(X))


def matched_risk_threshold(p, y, target_rate):
    """Largest approval set (lowest p first) whose default rate stays <= target_rate."""
    order = np.argsort(p, kind="stable")
    cum_rate = np.cumsum(y[order]) / np.arange(1, len(y) + 1)
    ok = np.nonzero(cum_rate <= target_rate)[0]
    return float(p[order][ok[-1]]) if len(ok) else 0.0


def tune(Xtr, ytr, Xva, yva):
    def objective(trial):
        params = {
            "eta": trial.suggest_float("eta", 0.01, 0.2, log=True),
            "max_depth": trial.suggest_int("max_depth", 3, 8),
            "min_child_weight": trial.suggest_float("min_child_weight", 1, 200, log=True),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
            "lambda": trial.suggest_float("lambda", 1e-3, 20, log=True),
            "alpha": trial.suggest_float("alpha", 1e-3, 20, log=True),
            "gamma": trial.suggest_float("gamma", 0, 5),
        }
        bst = fit(params, Xtr, ytr, Xva, yva, seed=SPLIT_SEED)
        trial.set_user_attr("rounds", bst.num_boosted_rounds())
        return roc_auc_score(yva, predict(bst, Xva))

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=SPLIT_SEED))
    study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=False)
    return study


def fit_small(Xs, ys, seed):
    """Self-employed-only model: params chosen by 5-fold CV on the small sample itself."""
    best = None
    for depth in (2, 3, 4):
        for mcw in (1, 5, 10):
            p = {**BASE_PARAMS, "eta": 0.05, "max_depth": depth, "min_child_weight": mcw,
                 "subsample": 0.8, "colsample_bytree": 0.8, "seed": seed}
            cv = xgb.cv(p, dmat(Xs, ys), num_boost_round=1000, nfold=5, stratified=True,
                        early_stopping_rounds=50, seed=seed)
            auc = cv["test-auc-mean"].iloc[-1]
            if best is None or auc > best[0]:
                best = (auc, p, len(cv))
    _, p, rounds = best
    bst = xgb.train(p, dmat(Xs, ys), num_boost_round=rounds)
    return bst, {k: p[k] for k in ("eta", "max_depth", "min_child_weight", "subsample", "colsample_bytree")}, rounds


def main(data_path):
    t0 = time.time()
    forms, X, y, _ = load(data_path)
    tr, va, te = split_index(forms, y, SPLIT_SEED)
    Xtr, Xva = X.iloc[tr], X.iloc[va]
    ytr, yva = y[tr], y[va]
    emp = forms["employment_type"].to_numpy()
    print(f"rows: train {len(tr)}, validation {len(va)}, test {len(te)} (test untouched here)")

    # Traditional rule on validation -> the risk level CreditSaathi must match
    trad_va = traditional_decision(forms["bureau_score"].iloc[va], emp[va], forms["pan"].iloc[va], BUREAU_CUTOFF)
    trad_rate = float(yva[trad_va].mean())
    print(f"Traditional on validation: approves {trad_va.mean():.3f}, default rate among approved {trad_rate:.4f}")

    # 1. Tune and train the main model
    study = tune(Xtr, ytr, Xva, yva)
    best = study.best_params
    print(f"best validation AUC {study.best_value:.4f} with {best}")
    main_bst = fit(best, Xtr, ytr, Xva, yva, seed=SPLIT_SEED)
    p_va = predict(main_bst, Xva)
    main_thr = matched_risk_threshold(p_va, yva, trad_rate)

    # 2. Transfer models for self-employed applicants
    rng = np.random.default_rng(SPLIT_SEED)
    se_tr = tr[emp[tr] == "Self-employed"]
    se_sample = np.sort(rng.choice(se_tr, size=SE_SAMPLE_SIZE, replace=False))
    sal_tr = tr[emp[tr] == "Salaried"]
    sal_va = va[emp[va] == "Salaried"]
    se_va = va[emp[va] == "Self-employed"]
    trad_se_rate = float(y[se_va][traditional_decision(
        forms["bureau_score"].iloc[se_va], emp[se_va], forms["pan"].iloc[se_va], BUREAU_CUTOFF)].mean())

    se_bst, se_params, se_rounds = fit_small(X.iloc[se_sample], y[se_sample], SPLIT_SEED)
    pooled = np.concatenate([sal_tr, se_sample])
    # early stopping on salaried validation rows only, so no extra self-employed labels are used
    tf_bst = fit(best, X.iloc[pooled], y[pooled], X.iloc[sal_va], y[sal_va], seed=SPLIT_SEED)
    se_thr = matched_risk_threshold(predict(se_bst, X.iloc[se_va]), y[se_va], trad_se_rate)
    tf_thr = matched_risk_threshold(predict(tf_bst, X.iloc[se_va]), y[se_va], trad_se_rate)

    # 3. Save artifacts
    main_bst.save_model(ART / f"{FILE_STEM}.json")
    se_bst.save_model(ART / f"{FILE_STEM}_se_only.json")
    tf_bst.save_model(ART / f"{FILE_STEM}_transfer.json")

    def model_cfg(thr, note):
        return {"pd_threshold": round(thr, 6), "score_cutoff": int(pd_to_score(thr)), "note": note}

    config = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "trained_on": "L&T Vehicle Loan Default (Kaggle train.csv), real Indian borrowers; target = default on first EMI",
        "split": {"seed": SPLIT_SEED, "train": len(tr), "validation": len(va), "test": len(te),
                  "stratified_by": "employment type and outcome"},
        "score_formula": "score = 300 + 600 * (1 - p_default), rounded",
        "approval_rule": "approve if score >= score_cutoff (score_cutoff = score at pd_threshold)",
        "threshold_method": "equal risk: largest approval set whose validation default rate does not exceed the Traditional rule's",
        "traditional_rule": {
            "bureau_cutoff": BUREAU_CUTOFF,
            "rule": "approve if bureau score >= bureau_cutoff; with no score, approve only if salaried and PAN given",
            "validation_default_rate_all": round(trad_rate, 4),
            "validation_default_rate_self_employed": round(trad_se_rate, 4),
        },
        "models": {
            "main": {**model_cfg(main_thr, "CreditSaathi model, all borrowers"), "file": f"{FILE_STEM}.json",
                     "params": best, "rounds": main_bst.num_boosted_rounds()},
            "se_only": {**model_cfg(se_thr, f"trained only on {SE_SAMPLE_SIZE} self-employed records"),
                        "file": f"{FILE_STEM}_se_only.json", "params": se_params, "rounds": se_rounds,
                        "training_rows": SE_SAMPLE_SIZE},
            "transfer": {**model_cfg(tf_thr, f"salaried borrowers + the same {SE_SAMPLE_SIZE} self-employed records"),
                         "file": f"{FILE_STEM}_transfer.json", "params": best, "rounds": tf_bst.num_boosted_rounds(),
                         "training_rows": int(len(pooled))},
        },
        "monotone_constraints": MONOTONE,
        "why_note": {"top_raised": 3, "top_lowered": 2, "min_abs_contribution": 0.005},
        "never_model_inputs": ["bureau_score", "date_of_birth", "age", "state", "fairness-group fields"],
    }
    (ART / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    trials = [{"number": t.number, "val_auc": t.value, "rounds": t.user_attrs.get("rounds"), **t.params}
              for t in study.trials]
    (ML / "reports" / "tuning.json").write_text(json.dumps(
        {"n_trials": N_TRIALS, "best_val_auc": study.best_value, "best_params": best, "trials": trials},
        indent=2), encoding="utf-8")
    print(f"thresholds: main {main_thr:.4f}, se_only {se_thr:.4f}, transfer {tf_thr:.4f}")
    print(f"done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/train.csv")
    main(ap.parse_args().data)
