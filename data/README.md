# Data

The models are trained on the **L&T Vehicle Loan Default Prediction** dataset (real Indian borrowers, L&T Financial Services, via Kaggle).

The CSV files are **not** stored in this repository (Kaggle licence). To retrain:

1. Download from https://www.kaggle.com/datasets/mamtadhaker/lt-vehicle-loan-default-prediction (free Kaggle account).
2. Put `train.csv` in this folder (`data/train.csv`).

`test.csv` from the same download has no `loan_default` labels, so it is not used.

| File | Rows | Use |
|---|---|---|
| `train.csv` | 233,154 | Training, validation and test (70/15/15 split inside `ml/train.py`) |
| `data_dictionary.csv` | 41 | Column descriptions (comes with the download) |

The trained model files in `ml/artifacts/` do not contain any borrower records.
