"""Loads the CreditSaathi scorer from ml/artifacts once (README 6.2). Never re-implement the model here."""
import json
import sys
from pathlib import Path

ML = Path(__file__).resolve().parents[2] / "ml" / "artifacts"
sys.path.insert(0, str(ML))

from scorer import Scorer  # noqa: E402  (ml/artifacts/scorer.py)

FEATURES = json.loads((ML / "features.json").read_text(encoding="utf-8"))
FIELD_LIMITS = {f["name"]: (f["min"], f["max"]) for f in FEATURES["fields"] if f.get("min") is not None}

scorer = Scorer()
