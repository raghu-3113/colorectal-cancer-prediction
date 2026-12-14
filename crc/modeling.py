"""Fixed comparisons on a reproducible stratified split. Positive class = Survived."""

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    classification_report,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from .data import CATEGORIES, FEATURES, NUMERIC, TARGET

SEED = 42
FOLDS = 5
TEST_SIZE = 0.2


def candidates() -> dict[str, Pipeline]:
    """Construct unfitted pipelines so scaling and category learning stay inside each fold."""
    preprocess = ColumnTransformer([
        ("numeric", StandardScaler(), list(NUMERIC)),
        ("categories", OneHotEncoder(handle_unknown="ignore", sparse_output=False), list(CATEGORIES)),
    ])
    classifiers = {
        "Prior baseline": DummyClassifier(strategy="prior"),
        "Logistic regression": LogisticRegression(max_iter=1000),
        "Balanced logistic": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "Gradient boosting": HistGradientBoostingClassifier(
            max_iter=60, max_leaf_nodes=7, l2_regularization=1,
            early_stopping=False, random_state=SEED,
        ),
    }
    return {
        name: Pipeline([("prepare", clone(preprocess)), ("model", model)])
        for name, model in classifiers.items()
    }


def threshold_counts(y_true: np.ndarray, scores: np.ndarray) -> dict[str, list[int]]:
    """Count predicted positives per actual class at each inclusive percentage cutoff."""
    cutoffs = np.arange(101) / 100
    counts = {}
    for label, key in ((1, "tp"), (0, "fp")):
        ordered = np.sort(scores[y_true == label])
        counts[key] = (len(ordered) - np.searchsorted(ordered, cutoffs, side="left")).tolist()
    return counts


def auc_interval(y_true: np.ndarray, scores: np.ndarray) -> list[float] | None:
    """DeLong normal interval for one fixed score vector on independent test rows."""
    positive = np.sort(scores[y_true == 1])
    negative = np.sort(scores[y_true == 0])
    if min(len(positive), len(negative)) < 2 or np.ptp(scores) == 0:
        return None

    def below(reference, query):
        # Average both boundaries so a tie contributes half a concordant pair.
        left = np.searchsorted(reference, query, side="left")
        right = np.searchsorted(reference, query, side="right")
        return (left + right) / (2 * len(reference))

    by_positive = below(negative, positive)
    by_negative = 1 - below(positive, negative)
    variance = (
        by_positive.var(ddof=1) / len(positive)
        + by_negative.var(ddof=1) / len(negative)
    )
    width = norm.ppf(0.975) * np.sqrt(variance)
    return np.clip(by_positive.mean() + np.array([-width, width]), 0, 1).tolist()


def evaluate(frame: pd.DataFrame) -> dict:
    """Compare fixed candidates without selecting or tuning on the test set."""
    x = frame[FEATURES]
    y = (frame[TARGET] == "Survived").astype(int).to_numpy()
    train, test, y_train, y_test = train_test_split(
        x, y, stratify=y, test_size=TEST_SIZE, random_state=SEED,
    )
    cv = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    models = {}
    # Bound native worker pools, including in the notebook and on large CI runners.
    with threadpool_limits(limits=1):
        for name, pipeline in candidates().items():
            auc = cross_val_score(pipeline, train, y_train, cv=cv, scoring="roc_auc", error_score="raise")
            pipeline.fit(train, y_train)
            scores = pipeline.predict_proba(test)[:, 1]
            predictions = (scores >= 0.5).astype(int)
            models[name] = {
                "fold_auc": auc.tolist(),
                "cv_auc": float(auc.mean()),
                "cv_sd": float(auc.std()),
                "test_auc": float(roc_auc_score(y_test, scores)),
                "test_auc_ci": auc_interval(y_test, scores),
                "accuracy": accuracy_score(y_test, predictions),
                "balanced_accuracy": balanced_accuracy_score(y_test, predictions),
                "brier": brier_score_loss(y_test, scores),
                "report": classification_report(
                    y_test, predictions, target_names=["Deceased", "Survived"],
                    zero_division=0, output_dict=True,
                ),
                "thresholds": threshold_counts(y_test, scores),
            }
    return {
        "seed": SEED, "folds": FOLDS, "train_size": len(train), "test_size": len(test),
        "test_survived": int(y_test.sum()), "models": models,
    }
