"""Independent checks of the trial endpoint, censoring and published aggregates."""

import json
import os
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from crc.trial import FEATURES, OUTPUT, SHA256, analyze, load_trial, outcome, survival_curve


class TrialTests(unittest.TestCase):
    def test_outcome_boundary(self):
        rows = pd.DataFrame({
            "time": [99, 100, 101, 99, 100, 101],
            "status": [1, 1, 1, 0, 0, 0],
        })
        expected = pd.Series([1, 1, 0, pd.NA, 0, 0], dtype="Int64")
        pd.testing.assert_series_equal(outcome(rows, 100), expected, check_names=False)

    def test_censoring_and_tied_events(self):
        # Four at risk initially. A death and censor on day 100 leave two at risk.
        rows = pd.DataFrame({"time": [100, 100, 365, 2500], "status": [1, 0, 1, 0]})
        points = survival_curve(rows)
        self.assertEqual(points[0]["estimate"], 1.0)
        self.assertAlmostEqual(points[2]["estimate"], 3 / 4)
        self.assertEqual(points[4]["at_risk"], 2)
        self.assertAlmostEqual(points[4]["estimate"], (3 / 4) * (1 / 2))

    def test_corrupt_input_and_prohibited_fields(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            load_trial(b"other dataset")
        self.assertTrue(set(FEATURES).isdisjoint(
            {"nodes", "node4", "id", "etype", "rx", "time", "status", "rownames"}
        ))

    def test_published_trial(self):
        report = json.loads(OUTPUT.read_text())
        self.assertEqual(report["sha256"], SHA256)
        self.assertEqual(report["participants"], 929)
        self.assertEqual(report["deaths"], 452)
        curve = report["curve"]
        self.assertEqual([p["quarter"] for p in curve], list(range(21)))
        self.assertEqual([curve[i]["at_risk"] for i in (4, 12, 20)], [852, 626, 511])
        self.assertTrue(all(0 <= p["lower"] <= p["estimate"] <= p["upper"] <= 1 for p in curve))
        self.assertTrue(all(x["estimate"] >= y["estimate"] for x, y in zip(curve, curve[1:])))
        result = report["experiment"]
        self.assertEqual((result["eligible"], result["deaths"], result["unknown"]), (928, 302, 1))
        self.assertAlmostEqual(result["mean_auc"], np.mean(result["fold_auc"]))
        bands = result["calibration"]
        self.assertEqual(sum(band["n"] for band in bands), 928)
        self.assertAlmostEqual(sum(band["n"] * band["observed"] for band in bands), 302)

    @unittest.skipUnless(os.getenv("CRC_TRIAL_FILE"), "Optional pinned trial CSV unavailable")
    def test_rebuild_and_independent_product_limit(self):
        data = Path(os.environ["CRC_TRIAL_FILE"]).read_bytes()
        frame = load_trial(data)
        built = analyze(data)
        saved = json.loads(OUTPUT.read_text())
        self.assertEqual(len(frame), 929)
        for point in built["curve"]:
            estimate = 1.0
            events = frame.loc[(frame.status == 1) & (frame.time <= point["day"])]
            for time, deaths in events.groupby("time").size().items():
                estimate *= 1 - deaths / (frame.time >= time).sum()
            self.assertAlmostEqual(point["estimate"], estimate)
        for key in ("fold_auc", "brier", "prior_brier"):
            np.testing.assert_allclose(
                built["experiment"][key], saved["experiment"][key], atol=1e-6
            )
