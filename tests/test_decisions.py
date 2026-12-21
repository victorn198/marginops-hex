from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

import duckdb
import numpy as np
import pandas as pd

from tools import verify_decisions as d


class DecisionChecks(unittest.TestCase):
    def test_product_entry_exit_are_not_manufactured_price_effects(self):
        data = pd.DataFrame([(1,2024,2,20),(2,2025,2,40)], columns=["ProductKey","y","q","r"])
        bridge = d.decompose(data)
        self.assertEqual(bridge["effects_usd"], {"volume": 0, "mix": 20, "price": 0})
        self.assertEqual(bridge["reconciliation_error_usd"], 0)
        with self.assertRaises(ValueError):
            d.decompose(data.iloc[:1])

    def test_scenario_neutral_and_unattainable_breakeven(self):
        cash, cost = Decimal("120"), Decimal("60")
        neutral = d.scenario(cash, cost, 0, 0, 0)
        self.assertEqual(neutral["gross_profit_usd"], cash-cost)
        self.assertEqual(neutral["required_volume_uplift"], 0)
        for discount in (50, 60):
            self.assertIsNone(d.scenario(cash, cost, discount, 0, 100)["required_volume_uplift"])
        self.assertGreater(d.scenario(cash, cost, 40, 0, 10)["required_volume_uplift"], 1)

    def test_cohort_uses_distinct_orders_same_day_and_full_365d(self):
        with duckdb.connect() as c:
            c.execute("""CREATE TABLE orders AS SELECT * FROM (VALUES
              (1,10,DATE '2023-01-01'),(1,10,DATE '2023-01-01'),(1,11,DATE '2023-01-01'),
              (2,20,DATE '2023-01-01'),(2,21,DATE '2024-01-01'),(3,30,DATE '2023-12-31'),
              (4,40,DATE '2024-12-31'),(4,41,DATE '2025-01-02')
            ) v(CustomerKey,OrderKey,DT)""")
            mature, partial = d.cohorts(c, date(2024,12,31))
            self.assertEqual((mature["customers"],mature["repeat_customers_365d"],mature["same_day_second_order"]), (3,2,1))
            self.assertEqual(mature["repurchase_365d"], 2/3)
            self.assertFalse(partial["mature_365d"])
            self.assertIsNone(partial["repurchase_365d"])
            self.assertEqual(partial["repeat_customers_as_of"], 0)

    def test_week_boundaries_and_scoped_cutoff(self):
        with duckdb.connect() as c:
            c.execute("""CREATE TABLE sales AS SELECT * FROM (VALUES
             (DATE '2025-01-01',1,100), (DATE '2025-01-06',1,5), (DATE '2025-01-20',1,3),
             (DATE '2025-01-26',1,1), (DATE '2025-02-02',1,999)
             ) v(OrderDate,Quantity,NetPrice)""")
            s = d.weekly_sales(c,date(2025,1,26))
            self.assertEqual(s.tolist(),[5,0,4])
            self.assertEqual(str(s.index[-1].date()),"2025-01-20")

    def test_future_changes_do_not_change_earlier_folds(self):
        s = pd.Series(100+np.sin(np.arange(130)/5), index=pd.date_range("2020-01-06", periods=130, freq="W-MON"))
        scores, folds = d.compare_models(s, 115)
        s.iloc[115:] = 999999
        self.assertEqual(d.compare_models(s,115), (scores,folds))
        self.assertTrue(all(row["origin"] < row["first_test_week"] for row in folds))
        self.assertEqual(scores["ridge_recursive"]["weeks_tested"],24)

    def test_default_snapshot_reproduces_business_and_published_cohorts(self):
        report = d.build_decision_report()
        self.assertAlmostEqual(report["decomposition"]["revenue_delta_usd"], -25091298.096, places=2)
        simulated = report["scenario_cases"][1]
        self.assertEqual(simulated["delta_gross_profit_usd"].quantize(Decimal(".01")),Decimal("-7198579.70"))
        self.assertAlmostEqual(float(simulated["required_volume_uplift"]),.2014551934553, places=10)
        forecast = report["forecast_reference"]
        self.assertAlmostEqual(forecast["scores"]["seasonal_naive_52w"]["wape"],.0444457957, places=8)
        self.assertEqual([r["best_on_historical_wape"] for r in forecast["historical_windows"]],
                         ["ridge_recursive","seasonal_naive_52w","seasonal_naive_52w"])
        rows = report["cohort_reference"]["cohorts"]
        self.assertEqual(len(rows),10)
        self.assertEqual([r["customers"] for r in rows], [20458,22969,16519,13562,4348,2638,2308,2273,1102,731])
        self.assertEqual((sum(r["same_day_second_order"] for r in rows),rows[-1]["repeat_customers_as_of"]), (103,127))
        self.assertIsNone(rows[-1]["repurchase_365d"])

    def test_failed_run_does_not_leave_a_previous_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"decision-checks.json"
            path.write_text('{"status":"passed"}')
            with self.assertRaises(duckdb.Error):
                d.verify_decisions(Path(tmp)/"missing",Path(tmp))
            self.assertEqual(json.loads(path.read_text())["status"], "failed")
        with self.assertRaisesRegex(ValueError,"Historical"):
            d.verify_decisions(d.DATA,d.ROOT/"outputs/verification")
