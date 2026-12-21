"""Test receipts and published checkpoints without changing any historical artifact."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import copy
from tempfile import TemporaryDirectory
import unittest
from tools import verify


def fresh_fixture(name):
    doc = json.loads((verify.REFERENCE / name).read_text())
    if name == "source-checks.json":
        keys = ("unmatched_sales_lines", "unmatched_normalized_lines", "header_mismatches",
                "dimension_mismatches", "measure_mismatches", "rows_without_order", "orders_without_rows")
        doc["checks"]["normalized_lineage"] = {"checked_order_lines": doc["checks"]["sales_source_rows"],
                                               **dict.fromkeys(keys, 0)}
    else:
        rows = [{"cohort_year": y} for y in range(2016, 2026)]
        rows[-1].update(mature_365d=False, repurchase_365d=None, repeat_customers_365d=None,
                        customers=731, repeat_customers_as_of=127)
        doc["cohort_reference"] = {"cutoff": "2025-12-31", "cohorts": rows}
        dates = [("2024-08-12", "2025-01-20"), ("2025-01-27", "2025-07-07"), ("2025-07-14", "2025-12-22")]
        doc["forecast_reference"]["historical_windows"] = [
            {"first_test_week": a, "last_test_week": b, "scores": copy.deepcopy(doc["forecast_reference"]["scores"])}
            for a, b in dates]
    return doc


class VerificationCliTests(unittest.TestCase):
    def test_money_tolerance_is_absolute_and_nan_fails(self):
        verify.require_close(100.001, "100.00", "0.01", "promoção")
        for bad in ("NaN", "Infinity", "100.02"):
            with self.assertRaises(ValueError):
                verify.require_close(bad, "100.00", "0.01", "promoção")

    def test_tracked_directory_refused(self):
        with self.assertRaises(ValueError):
            verify.check_destination(verify.REFERENCE)
        with self.assertRaises(ValueError):
            verify.check_destination(verify.ROOT / "data" / "published")

    def test_failed_rerun_keeps_first_receipt_and_never_reuses_pass(self):
        files = dict(verify.STEPS)
        def copy_good(argv, **_):
            n = files[Path(argv[-3]).name]
            (Path(argv[-1]) / n).write_text(json.dumps(fresh_fixture(n)))
        def corrupt(argv, **kwargs):
            copy_good(argv, **kwargs)
            if argv[-3].endswith("verify_decisions.py"):
                p = Path(argv[-1]) / "decision-checks.json"
                d = json.loads(p.read_text()); d["decomposition"]["effects_usd"]["mix"] += 50
                p.write_text(json.dumps(d))
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(StringIO()), contextlib.redirect_stderr(StringIO()):
            root = Path(tmp)
            self.assertEqual(0, verify.run(root, runner=copy_good))
            first = json.loads((root / "last-run.json").read_text())
            self.assertEqual(1, verify.run(root, runner=corrupt))
            last = json.loads((root / "last-run.json").read_text())
            self.assertEqual(last["status"], "failed")
            self.assertNotEqual(first["run"], last["run"])
            self.assertEqual(json.loads((root / first["run"] / "run.json").read_text())["status"], "passed")

    def test_published_amounts_and_new_sections_cannot_go_missing_or_change(self):
        for name, edits in {
            "source-checks.json": [(("year_summaries","2024","gross_sales_usd"), 0),
                                   (("year_summaries","2025","gross_margin"), 123.45),
                                   (("checks","normalized_lineage","measure_mismatches"), 1)],
            "decision-checks.json": [(("scenario_cases",1,"net_sales_usd"), 0),
                                     (("scenario_cases",1,"gross_profit_usd"), 0),
                                     (("forecast_reference","scores","ridge_recursive","mae_usd"), -1),
                                     (("forecast_reference","scores","seasonal_naive_52w","wape"), 0.95),
                                     (("cohort_reference","cohorts",-1,"repurchase_365d"), 0.17),
                                     (("forecast_reference","historical_windows"), [])],
        }.items():
            historical = json.loads((verify.REFERENCE / name).read_text())
            with self.subTest(name=name, stale=True), self.assertRaises(KeyError):
                verify.compare_headlines(name, historical, historical)
            for keys, bad in edits:
                doc = fresh_fixture(name)
                verify.at(doc, keys[:-1])[keys[-1]] = bad
                with self.subTest(name=name, field=keys), self.assertRaises(ValueError):
                    verify.compare_headlines(name, doc, historical)
