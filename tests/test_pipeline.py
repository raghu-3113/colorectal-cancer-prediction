"""Regression tests for data boundaries, metrics, and the committed dashboard report."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import cross_val_score

from crc.build import OUTPUT, build
from crc.data import DATASET, FEATURES, TARGET, cohort_counts, load_data
from crc.modeling import auc_interval, candidates, evaluate, threshold_counts


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = load_data()

    def test_public_report_matches_source(self):
        report = json.loads(OUTPUT.read_text())
        self.assertEqual(report["sha256"], hashlib.sha256(DATASET.read_bytes()).hexdigest())
        self.assertEqual(report["features"], FEATURES)
        self.assertEqual(report["cohorts"], cohort_counts(self.frame))
        self.assertEqual(len(self.frame), 89945)
        self.assertNotIn("Patient_ID", self.frame.columns)
        for row in report["cohorts"]:
            self.assertEqual(set(row), {"region", "age", "stage", "survived", "deceased"})
            self.assertGreaterEqual(min(row["survived"], row["deceased"]), 10)

    def test_rejects_invalid_input_without_overwriting_report(self):
        sample = pd.read_csv(DATASET, nrows=200)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "bad.csv"
            output = Path(temp) / "report.json"
            output.write_text("previous")
            for key, value in [
                ("Patient_ID", 2), ("Age", 19), ("Age", 30.5), ("BMI", np.inf),
                ("BMI", None), (TARGET, "Unknown"), ("Stage_at_Diagnosis", "V"),
                ("Physical_Activity_Level", "Unknown"), ("Region", "=1+1"),
            ]:
                with self.subTest(key=key, value=value):
                    damaged = sample.astype(object)
                    damaged.loc[0, key] = value
                    damaged.to_csv(source, index=False)
                    with self.assertRaises(ValueError):
                        build(source, output)
                    self.assertEqual(output.read_text(), "previous")
            sample.drop(columns=[TARGET]).to_csv(source, index=False)
            with self.assertRaises(ValueError):
                load_data(source)
            sample.assign(Survival_Status="Survived").to_csv(source, index=False)
            with self.assertRaises(ValueError):
                load_data(source)

    def test_refuses_small_groups(self):
        with self.assertRaisesRegex(ValueError, "Small outcome cell"):
            cohort_counts(self.frame.iloc[:500])

    def test_excludes_later_information(self):
        prohibited = {
            TARGET, "Patient_ID", "Treatment_Access", "Chemotherapy_Received",
            "Surgery_Received", "Radiotherapy_Received", "Follow_Up_Adherence",
            "Recurrence", "Time_to_Recurrence", "Region",
        }
        self.assertTrue(prohibited.isdisjoint(FEATURES))
        for pipeline in candidates().values():
            prepare = pipeline.named_steps["prepare"]
            self.assertFalse(hasattr(prepare, "transformers_"))
            self.assertEqual(prepare.remainder, "drop")
            self.assertEqual([col for _, _, cols in prepare.transformers for col in cols], FEATURES)

    def test_training_uses_training_rows_only(self):
        frame = self.frame.iloc[:600]
        with patch("crc.modeling.cross_val_score", wraps=cross_val_score) as cv:
            result = evaluate(frame)
        self.assertEqual(cv.call_count, 4)
        for call in cv.call_args_list:
            pipeline, train, _ = call.args
            self.assertEqual(len(train), 480)
            fitted = pipeline.named_steps["prepare"].named_transformers_["numeric"]
            np.testing.assert_allclose(fitted.mean_, train[["Age", "BMI"]].mean())
        self.assertEqual(result["test_size"], 120)
        baseline = result["models"]["Prior baseline"]
        self.assertEqual(baseline["test_auc"], 0.5)
        self.assertEqual(baseline["balanced_accuracy"], 0.5)
        self.assertEqual(baseline["accuracy"], result["test_survived"] / 120)
        for model in result["models"].values():
            self.assertEqual(len(model["fold_auc"]), 5)
            self.assertTrue(0 <= model["brier"] <= 1)

    def test_auc_interval_includes_ties_and_constant_baseline(self):
        y = np.repeat([0, 1], 40)
        scores = np.tile([0.1, 0.5, 0.5, 0.8], 20)
        self.assertIsNone(auc_interval(y, np.ones(80)))
        # Compare to direct pairwise rankings on this small fixture.
        p, n = scores[y == 1, None], scores[y == 0]
        wins = (p > n) + 0.5 * (p == n)
        se = np.sqrt(sum(wins.mean(axis).var(ddof=1) / 40 for axis in (0, 1)))
        expected = wins.mean() + np.array([-1.959964, 1.959964]) * se
        np.testing.assert_allclose(auc_interval(y, scores), expected)

    def test_exact_threshold_ties_and_extremes(self):
        y = np.array([0, 0, 0, 1, 1, 1])
        scores = np.array([0.0, 0.499, 0.5, 0.5, 0.74, 1.0])
        counts = threshold_counts(y, scores)
        for threshold in range(101):
            _, fp, _, tp = confusion_matrix(y, scores >= threshold / 100).ravel()
            self.assertEqual(counts["tp"][threshold], tp)
            self.assertEqual(counts["fp"][threshold], fp)
