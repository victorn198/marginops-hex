"""Independent decision, cohort and temporal checks on the published demo snapshot."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
from itertools import permutations
import json
from tempfile import NamedTemporaryFile
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/published"
OUT = ROOT / "outputs/local/verification"
BASE_YEAR, CURRENT_YEAR = 2024, 2025
HORIZON, FOLDS = 4, 6


def decompose(product_year, baseline=BASE_YEAR, current=CURRENT_YEAR):
    """Symmetric three-factor Shapley with observed-price carry for entry/exit."""
    if set(product_year.y) != {baseline, current}:
        raise ValueError("Both comparison years must contain sales")
    q = product_year.pivot(index="ProductKey", columns="y", values="q").fillna(0)
    r = product_year.pivot(index="ProductKey", columns="y", values="r").fillna(0).reindex(q.index)
    q0, q1 = (q[y].to_numpy(dtype=float) for y in (baseline, current))
    r0, r1 = (r[y].to_numpy(dtype=float) for y in (baseline, current))
    if min(q0.sum(), q1.sum()) <= 0:
        raise ValueError("Both years need positive aggregate units")
    p0 = np.divide(r0, q0, out=np.zeros_like(r0), where=q0 > 0)
    p1 = np.divide(r1, q1, out=np.zeros_like(r1), where=q1 > 0)
    p0 = np.where(q0 > 0, p0, p1)
    p1 = np.where(q1 > 0, p1, p0)
    factors = {"volume": (q0.sum(), q1.sum()), "mix": (q0/q0.sum(), q1/q1.sum()), "price": (p0, p1)}

    def revenue(state):
        return float(state["volume"] * np.dot(state["mix"], state["price"]))

    effects = dict.fromkeys(factors, 0.)
    for sequence in permutations(factors):
        state = {k: v[0] for k, v in factors.items()}
        previous = revenue(state)
        for key in sequence:
            state[key] = factors[key][1]
            value = revenue(state)
            effects[key] += (value - previous) / 6
            previous = value
    delta = float(r1.sum() - r0.sum())
    error = sum(effects.values()) - delta
    if not np.isfinite(error) or abs(error) >= .01:
        raise ValueError(f"Revenue bridge does not reconcile to one cent: {error}")
    return {"baseline_year": baseline, "current_year": current, "revenue_delta_usd": delta,
            "effects_usd": effects, "reconciliation_error_usd": error,
            "method": "Symmetric Shapley across aggregate units, product unit shares and average net unit prices; all 6 permutations."}


def scenario(revenue, cogs, discount, inflation, uplift):
    d, i, u = (Decimal(v) / 100 for v in (discount, inflation, uplift))
    net, cost = revenue * (1 - d) * (1 + u), cogs * (1 + i) * (1 + u)
    contribution = revenue * (1 - d) - cogs * (1 + i)
    gp = revenue - cogs
    return {"additional_discount_pct": discount, "cost_inflation_pct": inflation,
            "assumed_volume_uplift_pct": uplift, "net_sales_usd": net, "cogs_usd": cost,
            "gross_profit_usd": net-cost, "delta_gross_profit_usd": net-cost-gp,
            "required_volume_uplift": gp / contribution - 1 if contribution > 0 else None}


def cohorts(connection, cutoff):
    """All markets; one CustomerKey record, one distinct order, inclusive cutoff."""
    rows = connection.execute("""
        WITH order_days AS (
            SELECT DISTINCT CustomerKey, OrderKey, DT::DATE AS day
            FROM orders WHERE DT::DATE <= ?
        ), purchases AS (
            SELECT *, row_number() OVER (PARTITION BY CustomerKey ORDER BY day, OrderKey) AS n
            FROM order_days
        ), first_two AS (
            SELECT CustomerKey, min(day) FILTER (WHERE n=1) AS first_day,
                   min(day) FILTER (WHERE n=2) AS next_day FROM purchases GROUP BY 1
        )
        SELECT year(first_day), count(*), (max(first_day) + 365 <= ?) AS mature,
               CASE WHEN mature THEN count(*) FILTER (WHERE next_day <= first_day + 365) END,
               count(next_day), count(*) FILTER (WHERE next_day=first_day)
        FROM first_two GROUP BY 1 ORDER BY 1
    """, [cutoff, cutoff]).fetchall()
    if not rows:
        raise ValueError("No orders before cohort cutoff")
    return [{"cohort_year": year, "customers": n, "mature_365d": mature,
             "repeat_customers_365d": repeat, "repurchase_365d": repeat/n if mature else None,
             "repeat_customers_as_of": ever, "repurchase_as_of": ever/n,
             "same_day_second_order": same_day} for year, n, mature, repeat, ever, same_day in rows]


def weekly_sales(connection, cutoff):
    frame = connection.execute("""
        WITH scoped AS (SELECT * FROM sales WHERE OrderDate::DATE <= ?),
        bounds AS (SELECT min(OrderDate)::DATE lo,max(OrderDate)::DATE hi FROM scoped),
        a AS (SELECT date_trunc('week',OrderDate)::DATE AS week_start,
                     sum(Quantity*NetPrice)::DOUBLE AS net FROM scoped GROUP BY 1)
        SELECT week_start,net FROM a,bounds
        WHERE week_start >= lo AND week_start+INTERVAL 7 DAY <= hi+INTERVAL 1 DAY
        ORDER BY week_start
    """, [cutoff]).df()
    if frame.empty:
        raise ValueError("No complete weeks to evaluate")
    return frame.set_index("week_start")["net"].asfreq("W-MON", fill_value=0)


def feature(history, day):
    a = np.asarray(history, dtype=float)
    week = int(day.isocalendar().week)
    return np.array([a[-1], a[-2], a[-4], a[-13], a[-52], a[-4:].mean(), a[-13:].mean(),
                     len(a), np.sin(2*np.pi*week/52.18), np.cos(2*np.pi*week/52.18)])


def ridge_fit_predict(train, horizon=HORIZON, alpha=10.):
    history = train.to_numpy(dtype=float)
    if len(train) <= 52:
        raise ValueError("Ridge needs observed annual lags and training targets")
    X = np.array([feature(history[:n], train.index[n]) for n in range(52, len(history))])
    y = history[52:]
    center, scale = X.mean(axis=0), X.std(axis=0)
    scale = np.where(scale < 1e-8, 1., scale)
    X = np.column_stack([np.ones(len(X)), (X-center)/scale])
    penalty = np.eye(X.shape[1])*alpha
    penalty[0, 0] = 0
    coef = np.linalg.solve(X.T@X+penalty, X.T@y)
    path, result = list(history), []
    for step in range(horizon):
        day = train.index[-1] + pd.Timedelta(weeks=step+1)
        x = np.r_[1., (feature(path, day)-center)/scale]
        value = max(0., float(x@coef))
        path.append(value)
        result.append(value)
    return np.array(result)


def compare_models(series, stop):
    span = FOLDS * HORIZON
    if stop > len(series) or stop-span <= 52:
        raise ValueError("Insufficient history for a complete 6-origin window")
    folds = []
    for cutoff in range(stop-span, stop, HORIZON):
        train = series.iloc[:cutoff]
        actual = series.iloc[cutoff:cutoff+HORIZON].to_numpy()
        seasonal = train.iloc[-52:-52+HORIZON].to_numpy()
        if len(actual) != HORIZON or train.index.max() >= series.index[cutoff]:
            raise ValueError("Incomplete or overlapping temporal holdout")
        for name, pred in [("ridge_recursive", ridge_fit_predict(train)), ("seasonal_naive_52w", seasonal)]:
            folds.append({"origin": str(train.index.max().date()), "first_test_week": str(series.index[cutoff].date()),
                          "model": name, "absolute_error_sum": float(np.abs(actual-pred).sum()),
                          "actual_sum": float(actual.sum()), "n": len(actual)})
    scores = {}
    for name in ("ridge_recursive", "seasonal_naive_52w"):
        selected = [f for f in folds if f["model"] == name]
        errors = sum(f["absolute_error_sum"] for f in selected)
        total, n = sum(f["actual_sum"] for f in selected), sum(f["n"] for f in selected)
        if total <= 0:
            raise ValueError("WAPE is undefined for a zero-revenue evaluation window")
        scores[name] = {"wape": errors/total, "mae_usd": errors/n, "origins": FOLDS, "weeks_tested": n}
    return scores, folds


def forecast(series):
    n, span = len(series), FOLDS * HORIZON
    scores, folds = compare_models(series, n)
    winner = min(scores, key=lambda name: scores[name]["wape"])
    future = ridge_fit_predict(series) if winner == "ridge_recursive" else series.iloc[-52:-52+HORIZON].to_numpy()
    stability = []
    for shift in (2*span, span, 0):
        stop = n-shift
        window, _ = (scores, folds) if not shift else compare_models(series, stop)
        stability.append({"first_test_week": str(series.index[stop-span].date()), "last_test_week": str(series.index[stop-1].date()),
                          "scores": window, "best_on_historical_wape": min(window, key=lambda model: window[model]["wape"])})
    return {"complete_week_count": n, "first_week": str(series.index[0].date()), "last_week": str(series.index[-1].date()),
            "scores": scores, "best_on_historical_wape": winner, "next_four_weeks_usd": future.tolist(),
            "validation": "6 non-overlapping rolling origins; 4-week recursive horizon; fixed alpha; training and scaling use only past observations; no future actual lags. Historical comparison, not guaranteed future accuracy.",
            "folds": folds, "historical_windows": stability}


def build_decision_report(data_dir=DATA):
    with duckdb.connect() as connection:
        connection.execute("SET memory_limit='2GB'")
        for table in ("sales", "orders"):
            connection.read_parquet(str(Path(data_dir) / f"{table}.parquet")).create_view(table)
        grouped = connection.execute("""SELECT ProductKey,year(OrderDate) y,sum(Quantity)::DOUBLE q,
              sum(Quantity*NetPrice)::DOUBLE r FROM sales WHERE year(OrderDate) IN (?,?) GROUP BY 1,2""",
              [BASE_YEAR, CURRENT_YEAR]).df()
        bridge = decompose(grouped)
        revenue, cost = connection.execute("""SELECT sum(Quantity*NetPrice),sum(Quantity*UnitCost)
            FROM sales WHERE year(OrderDate)=?""", [CURRENT_YEAR]).fetchone()
        scenarios = [scenario(revenue, cost, *values) for values in [(0,0,0), (5,10,15), (20,25,50)]]
        if scenarios[0]["gross_profit_usd"] != revenue-cost:
            raise ValueError("The neutral scenario does not reproduce the baseline")
        end = date(CURRENT_YEAR, 12, 31)
        observed = connection.execute("SELECT max(OrderDate)::DATE FROM sales").fetchone()[0]
        if not observed or observed < end:
            raise ValueError("The reference year has not closed; cannot report full-year results")
        buyers = cohorts(connection, end)
        predictions = forecast(weekly_sales(connection, end))
    return {"status": "passed", "decomposition": bridge, "scenario_cases": scenarios,
              "forecast_reference": predictions,
              "cohort_reference": {"cutoff": str(end), "scope": "All markets; distinct orders per CustomerKey, not persons. First cohort is left-censored at source start.",
                                   "cohorts": buyers}}


def save_report(target, report):
    text = json.dumps(report, indent=2, default=str, allow_nan=False) + "\n"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                           prefix=".decision-", suffix=".partial", delete=False) as temp:
        temp.write(text)
        tmp = Path(temp.name)
    tmp.replace(target)


def verify_decisions(data_dir=DATA, output_dir=OUT):
    output_dir = Path(output_dir).resolve()
    protected = (ROOT / "outputs/verification").resolve()
    if output_dir.is_relative_to(protected):
        raise ValueError("Historical Hex evidence is read-only; choose a local output directory")
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "decision-checks.json"
    try:
        result = build_decision_report(data_dir)
    except Exception as exc:
        save_report(target, {"status": "failed", "error_type": type(exc).__name__})
        raise
    save_report(target, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    result = verify_decisions(args.data_dir, args.output_dir)
    print(json.dumps({"status": result["status"], "historical_winner": result["forecast_reference"]["best_on_historical_wape"],
                      "report": str(args.output_dir/"decision-checks.json")}))
