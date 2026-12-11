"""Synthetic metrics fixtures test the collector, not real ASIC PPA/signoff."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.collect_openlane_metrics import assess_metrics, collect_report, select_metrics


class OpenLaneMetricsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / "run"
        self.final = self.run / "final"
        self.final.mkdir(parents=True)
        self.metrics = {
            "design__instance__area": 123.0, "power__total": 0.001,
            "timing__setup__ws": 0.1, "timing__setup__ws__corner:slow": 0.1,
            "timing__hold__ws": 0.2, "timing__hold__ws__corner:fast": 0.2,
            "timing__setup__tns": 0, "timing__hold__tns": 0,
            "timing__setup_vio__count": 0, "timing__hold_vio__count": 0,
            "route__drc_errors": 0, "magic__drc_error__count": 0,
            "klayout__drc_error__count": 0, "design__lvs_error__count": 0,
            "design__critical_disconnected_pin__count": 0,
            "route__antenna_violation__count": 0,
            "design__max_cap_violation__count__corner:slow": 0,
            "design__max_slew_violation__count__corner:slow": 0,
            "design__max_fanout_violation__count__corner:slow": 0,
        }
        for kind in ("gds", "spef"):
            directory = self.final / kind
            directory.mkdir()
            (directory / f"synthetic.{kind}").write_bytes(b"unit-test artifact, not layout")

    def test_final_not_newest_intermediate_is_selected(self):
        final_path = self.final / "metrics.json"
        final_path.write_text(json.dumps(self.metrics))
        intermediate = self.run / "99-step/metrics.json"
        intermediate.parent.mkdir()
        intermediate.write_text("{}")
        self.assertEqual(select_metrics(self.run), final_path)
        report = collect_report(self.run, self.root / "summary.md")
        self.assertEqual(report["assessment"]["status"], "REVIEW_READY")
        self.assertEqual(report["snapshot"], "final")
        self.assertTrue((self.root / "summary.json").is_file())
        self.assertIn("not full NPU", (self.root / "summary.md").read_text())

    def test_missing_final_is_not_silently_accepted(self):
        intermediate = self.run / "10-step/metrics.json"
        intermediate.parent.mkdir()
        intermediate.write_text(json.dumps(self.metrics))
        with self.assertRaisesRegex(FileNotFoundError, "no final"):
            select_metrics(self.run)
        report = collect_report(self.run, self.root / "diagnostics.md", allow_intermediate=True)
        self.assertEqual(report["snapshot"], "INTERMEDIATE")
        self.assertEqual(report["assessment"]["status"], "INCOMPLETE")

    def test_corner_failure_is_not_hidden_by_passing_aggregate(self):
        self.metrics["timing__setup__ws__corner:slow"] = -0.5
        assessment = assess_metrics(self.metrics, self.run, True)
        self.assertEqual(assessment["status"], "FAIL")
        self.assertIn("corner:slow", assessment["failures"][0])

    def test_hold_drc_lvs_or_endpoint_violations_fail(self):
        for key, value in [
            ("timing__hold__ws", -0.1), ("timing__setup_vio__count", 1),
            ("timing__hold_vio__count", 1), ("timing__setup__tns", -3),
            ("route__drc_errors", 2), ("magic__drc_error__count", 1),
            ("klayout__drc_error__count", 1), ("design__lvs_error__count", 1),
        ]:
            with self.subTest(key=key):
                assessment = assess_metrics({**self.metrics, key: value}, self.run, True)
                self.assertEqual(assessment["status"], "FAIL")

    def test_missing_lvs_is_not_zero_errors(self):
        del self.metrics["design__lvs_error__count"]
        self.assertEqual(assess_metrics(self.metrics, self.run, True)["status"], "INCOMPLETE")

    def test_electrical_or_antenna_violations_cannot_pass_review(self):
        for key in (
            "route__antenna_violation__count",
            "design__max_cap_violation__count__corner:slow",
            "design__max_slew_violation__count__corner:slow",
            "design__max_fanout_violation__count__corner:slow",
        ):
            with self.subTest(key=key):
                failing = {**self.metrics, key: 1}
                self.assertEqual(assess_metrics(failing, self.run, True)["status"], "FAIL")
                missing = dict(self.metrics)
                del missing[key]
                self.assertEqual(assess_metrics(missing, self.run, True)["status"], "INCOMPLETE")

    def test_passing_electrical_aggregate_cannot_hide_bad_corner(self):
        metrics = {**self.metrics, "design__max_slew_violation__count": 0,
                   "design__max_slew_violation__count__corner:fast": 3}
        self.assertEqual(assess_metrics(metrics, self.run, True)["status"], "FAIL")

    def test_nonfinite_null_boolean_or_invalid_metric_is_incomplete(self):
        for value in (float("nan"), float("inf"), "Infinity", None, False, "unknown"):
            with self.subTest(value=value):
                metrics = {**self.metrics, "timing__hold__ws": value}
                self.assertEqual(assess_metrics(metrics, self.run, True)["status"], "INCOMPLETE")

    def test_empty_layout_artifact_is_incomplete(self):
        (self.final / "gds/synthetic.gds").write_bytes(b"")
        self.assertEqual(assess_metrics(self.metrics, self.run, True)["status"], "INCOMPLETE")

    def test_aggregate_only_timing_needs_corner_identity(self):
        del self.metrics["timing__setup__ws__corner:slow"]
        self.assertEqual(assess_metrics(self.metrics, self.run, True)["status"], "INCOMPLETE")

    def test_container_of_multiple_runs_is_not_auto_selected(self):
        with self.assertRaises(FileNotFoundError):
            select_metrics(self.root)


if __name__ == "__main__":
    unittest.main()
