import json
import unittest
from pathlib import Path

from app.ml_contract import (
    assert_no_temporal_leakage,
    expanding_folds,
    metric_bundle,
    series_id,
    validate_calendar,
)


class MLContractTests(unittest.TestCase):
    def test_series_id_is_stable_and_dimension_sensitive(self):
        item = {"indicator": "CPI", "frequency": "monthly", "unit": "index"}
        self.assertEqual(series_id(item), series_id(dict(reversed(tuple(item.items())))))
        self.assertNotEqual(series_id(item), series_id({**item, "frequency": "annual"}))

    def test_expanding_folds_do_not_overlap_train_and_test(self):
        periods = [f"2020-{month:02d}" for month in range(1, 13)]
        folds = expanding_folds(periods, initial_train_size=6, horizon=2, step=2)
        self.assertEqual(len(folds), 3)
        for fold in folds:
            self.assertLess(max(fold.train_periods), fold.origin)
            self.assertFalse(set(fold.train_periods) & set(fold.test_periods))

    def test_future_data_is_rejected(self):
        with self.assertRaises(ValueError):
            assert_no_temporal_leakage(["2024Q1", "2024Q2"], "2024Q3", {"external": ["2024Q4"]})

    def test_calendar_gap_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_calendar(["2024-01", "2024-03"], "monthly")

    def test_metrics_and_zero_mase_scale(self):
        result = metric_bundle([2, 4], [1, 5], [3, 3], seasonal_period=1)
        self.assertEqual(result["mae"], 1.0)
        self.assertEqual(result["rmse"], 1.0)
        self.assertIsNone(result["mase"])

    def test_report_schema_is_valid_json(self):
        path = Path(__file__).parents[1] / "docs" / "schemas" / "ml_evaluation_report.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0")
        self.assertIn("metrics_by_series", schema["required"])


if __name__ == "__main__":
    unittest.main()
