"""Compare denormalized sales with the order header + row representation."""
from __future__ import annotations


def verify_lineage(connection) -> dict[str, int]:
    """Audit all dates, all line IDs and all attributes available on both paths.

    The connection must contain the sales, orders and orderrows relations. The
    source verifier separately checks uniqueness, FX and dimension integrity.
    """
    keys = ("checked_order_lines", "unmatched_sales_lines", "unmatched_normalized_lines",
            "header_mismatches", "dimension_mismatches", "measure_mismatches",
            "rows_without_order", "orders_without_rows")
    result = connection.execute("""
        WITH normalized AS (
          SELECT r.OrderKey, r.RowNumber, o.OrderKey AS header_key, o.DT, o.DeliveryDate,
                 o.CustomerKey, o.StoreKey, o.CurrencyCode, r.ProductKey, r.Quantity,
                 r.UnitPrice, r.NetPrice, r.UnitCost, true AS present
          FROM orderrows AS r LEFT JOIN orders AS o ON r.OrderKey = o.OrderKey
        ), matches AS (
          SELECT s.present AS in_sales, n.present AS in_normalized, n.header_key,
                 (s.OrderDate, s.DeliveryDate, s.CurrencyCode) IS DISTINCT FROM
                    (n.DT, n.DeliveryDate, n.CurrencyCode) AS header_diff,
                 (s.CustomerKey, s.StoreKey, s.ProductKey) IS DISTINCT FROM
                    (n.CustomerKey, n.StoreKey, n.ProductKey) AS dimension_diff,
                 (s.Quantity, s.UnitPrice, s.NetPrice, s.UnitCost) IS DISTINCT FROM
                    (n.Quantity, n.UnitPrice, n.NetPrice, n.UnitCost) AS measure_diff
          FROM (SELECT *, true AS present FROM sales) AS s
          FULL OUTER JOIN normalized AS n
            ON s.OrderKey = n.OrderKey AND s.LineNumber = n.RowNumber
        )
        SELECT count(*), count(*) FILTER (WHERE in_normalized IS NULL),
               count(*) FILTER (WHERE in_sales IS NULL),
               count(*) FILTER (WHERE in_sales AND in_normalized AND header_diff),
               count(*) FILTER (WHERE in_sales AND in_normalized AND dimension_diff),
               count(*) FILTER (WHERE in_sales AND in_normalized AND measure_diff),
               count(*) FILTER (WHERE in_normalized AND header_key IS NULL),
               (SELECT count(*) FROM orders ANTI JOIN orderrows USING (OrderKey))
        FROM matches
    """).fetchone()
    counts = dict(zip(keys, result, strict=True))
    issues = {key: value for key, value in counts.items() if key != "checked_order_lines" and value}
    if issues or not counts["checked_order_lines"]:
        raise ValueError(f"Order-line lineage failed: {issues or 'no source lines'}")
    return counts
