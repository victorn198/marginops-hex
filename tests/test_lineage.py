import unittest

import duckdb

from tools.verify_lineage import verify_lineage


class LineageTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""CREATE TABLE sales AS SELECT n OrderKey, 1 LineNumber,
            DATE '2024-01-01' OrderDate, DATE '2024-01-02' DeliveryDate,
            2 CustomerKey, 3 StoreKey, n+100 ProductKey, 'USD' CurrencyCode,
            2 Quantity, 12::DECIMAL(8,2) UnitPrice, 10::DECIMAL(8,2) NetPrice,
            4::DECIMAL(8,2) UnitCost FROM range(1,3) t(n)""")
        self.db.execute("""CREATE TABLE orders AS SELECT OrderKey, OrderDate DT, DeliveryDate,
            CustomerKey, StoreKey, CurrencyCode FROM sales""")
        self.db.execute("""CREATE TABLE orderrows AS SELECT OrderKey,LineNumber RowNumber,ProductKey,
            Quantity,UnitPrice,NetPrice,UnitCost FROM sales""")

    def test_all_source_lines_reconcile(self):
        result = verify_lineage(self.db)
        self.assertEqual(result.pop("checked_order_lines"), 2)
        self.assertTrue(all(n == 0 for n in result.values()))

    def test_redistributed_products_change_no_year_totals_but_fail(self):
        self.db.execute("UPDATE orderrows SET ProductKey=203-ProductKey")
        with self.assertRaisesRegex(ValueError, "'dimension_mismatches': 2"):
            verify_lineage(self.db)

    def test_equal_and_opposite_price_movements_fail(self):
        self.db.execute("UPDATE orderrows SET NetPrice=NetPrice+CASE WHEN OrderKey=1 THEN 1 ELSE -1 END")
        with self.assertRaisesRegex(ValueError, "'measure_mismatches': 2"):
            verify_lineage(self.db)

    def test_missing_header_and_both_unmatched_sides_fail(self):
        self.db.execute("DELETE FROM orders WHERE OrderKey=1")
        self.db.execute("UPDATE orderrows SET RowNumber=4 WHERE OrderKey=2")
        with self.assertRaises(ValueError) as ctx:
            verify_lineage(self.db)
        for message in ("'rows_without_order': 1", "'unmatched_sales_lines': 1", "'unmatched_normalized_lines': 1"):
            self.assertIn(message, str(ctx.exception))
