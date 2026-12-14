"""Independent longitudinal case study using the survival package's colon trial."""

import argparse
import hashlib
import io
import logging
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
from scipy.stats import CensoredData, ecdf
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .build import save_report
from .data import ROOT
from .modeling import FOLDS, SEED

REVISION = "cc03c29690889dbe83089f5206e2422db8c3f71f"
URL = f"https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/{REVISION}/csv/survival/colon.csv"
SHA256 = "6f3472a64f696e3195daa198f054180c3e4c66408f7fb8c548c6f4c7b8f898ee"
OUTPUT = ROOT / "web" / "trial.json"
DAYS = 3 * 365
# Exclude both inconsistent node fields, treatment assignment and post-baseline events.
BINARY = ["sex", "obstruct", "perfor", "adhere", "surg"]
CATEGORICAL = ["extent", "differ"]
FEATURES = ["age", *BINARY, *CATEGORICAL]


def load_trial(data: bytes) -> pd.DataFrame:
    """Accept only the pinned file and retain one overall survival row per participant."""
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Trial checksum mismatch. Expected the pinned survival/colon.csv.")
    frame = pd.read_csv(io.BytesIO(data), usecols=["id", "etype", "time", "status", *FEATURES])
    pairs = pd.crosstab(frame["id"], frame["etype"])
    if list(pairs) != [1, 2] or pairs.shape[0] != 929 or not pairs.eq(1).all().all():
        raise ValueError("Expected one recurrence and one death record per participant.")
    trial = frame.loc[frame["etype"] == 2].drop(columns=["id", "etype"]).reset_index(drop=True)
    if not trial["time"].gt(0).all() or not trial["status"].isin([0, 1]).all():
        raise ValueError("Invalid follow-up time or event status.")
    return trial


def survival_curve(frame: pd.DataFrame) -> list[dict]:
    """Kaplan–Meier estimates and pointwise log-log Greenwood intervals, sampled quarterly."""
    time = frame["time"].to_numpy()
    event = frame["status"].to_numpy() == 1
    survival = ecdf(CensoredData.right_censored(time, ~event)).sf
    limits = survival.confidence_interval(confidence_level=0.95, method="log-log")
    points = []
    for quarter in range(21):
        day = round(quarter * 365 / 4)
        points.append({
            "quarter": quarter,
            "day": day,
            "estimate": float(survival.evaluate(day)),
            "lower": float(limits.low.evaluate(day)),
            "upper": float(limits.high.evaluate(day)),
            "at_risk": int((time >= day).sum()),
        })
    return points


def outcome(frame: pd.DataFrame, horizon: int = DAYS) -> pd.Series:
    """Death by day H is positive. Earlier censoring makes the binary label unknown."""
    time = frame["time"]
    event = frame["status"].eq(1)
    return (event & time.le(horizon)).astype("Int64").mask(~event & time.lt(horizon))


def classifier():
    """Learn category levels and the mode for missing differentiation inside each fold."""
    categories = make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore"),
    )
    prepare = ColumnTransformer([
        ("age", StandardScaler(), ["age"]),
        ("indicators", "passthrough", BINARY),
        ("pathology", categories, CATEGORICAL),
    ])
    return make_pipeline(prepare, LogisticRegression(max_iter=1000))


def evaluate_trial(frame: pd.DataFrame) -> dict:
    """Internal cross-validation with one out-of-fold score per observed endpoint."""
    labels = outcome(frame)
    known = labels.notna()
    x = frame.loc[known, FEATURES].reset_index(drop=True)
    y = labels.loc[known].to_numpy(dtype=int)
    scores = np.full(len(y), np.nan)
    prior = np.full(len(y), np.nan)
    folds = []
    split = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    for train, test in split.split(x, y):
        model = classifier().fit(x.iloc[train], y[train])
        scores[test] = model.predict_proba(x.iloc[test])[:, 1]
        prior[test] = y[train].mean()
        folds.append(float(roc_auc_score(y[test], scores[test])))

    # Equal-sized groups ordered by held-out score permit aggregate calibration checks.
    bands = []
    for idx in np.array_split(np.argsort(scores, kind="stable"), 5):
        bands.append({
            "n": len(idx),
            "predicted": float(scores[idx].mean()),
            "observed": float(y[idx].mean()),
        })
    return {
        "day": DAYS,
        "eligible": len(y),
        "unknown": int(labels.isna().sum()),
        "deaths": int(y.sum()),
        "fold_auc": folds,
        "mean_auc": float(np.mean(folds)),
        "sd_auc": float(np.std(folds)),
        "brier": float(brier_score_loss(y, scores)),
        "prior_brier": float(brier_score_loss(y, prior)),
        "calibration": bands,
    }


def analyze(data: bytes) -> dict:
    frame = load_trial(data)
    return {
        "schema": 1,
        "sha256": SHA256,
        "participants": len(frame),
        "deaths": int(frame["status"].sum()),
        "curve": survival_curve(frame),
        "experiment": evaluate_trial(frame),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="Local copy of the pinned CSV")
    source.add_argument("--download", action="store_true", help="Read the pinned public CSV in memory")
    args = parser.parse_args()
    try:
        if args.download:
            with urlopen(URL, timeout=30) as response:
                data = response.read(100_000)
        else:
            data = args.file.read_bytes()
        save_report(analyze(data), OUTPUT)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
