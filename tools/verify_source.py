"""Offline source reconciliation; run directly or with python -m tools.verify_source."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import duckdb

if __package__:
    from .snapshot_contract import require, verify_snapshot
else:
    from snapshot_contract import require, verify_snapshot

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data" / "published"
DEFAULT_OUTPUT = ROOT / "outputs" / "local" / "verification"


def reconcile(c, data_dir, manifest):
    if __package__:
        from .verify_lineage import verify_lineage
    else:
        from verify_lineage import verify_lineage
    c.execute("SET memory_limit='2GB'").fetchall()
    checks = verify_snapshot(c, data_dir, manifest)
    for table,key in [('orders','OrderKey'),('customer','CustomerKey'),('product','ProductKey'),('store','StoreKey')]:
        duplicates=c.execute(f'SELECT count(*)-count(DISTINCT {key}) FROM {table}').fetchone()[0]
        require(duplicates == 0, f'{table}: duplicate or NULL key')
        checks[f'{table}_duplicate_keys']=duplicates

    for table,cols in [('sales','OrderKey, LineNumber'),('orderrows','OrderKey, RowNumber')]:
        duplicates=c.execute(f'SELECT sum(n-1) FROM (SELECT count(*) n FROM {table} GROUP BY {cols} HAVING count(*)>1)').fetchone()[0] or 0
        require(duplicates == 0, f'{table}: duplicate grain')
        checks[f'{table}_duplicate_rows']=duplicates

    join='FROM sales s LEFT JOIN product p USING(ProductKey) LEFT JOIN customer c USING(CustomerKey) LEFT JOIN store st USING(StoreKey)'
    row=c.execute('SELECT count(*),count(*) FILTER (WHERE p.ProductKey IS NULL),count(*) FILTER (WHERE c.CustomerKey IS NULL),count(*) FILTER (WHERE st.StoreKey IS NULL) '+join).fetchone()
    require(row == (manifest['tables']['sales']['rows'], 0, 0, 0), f'dimension join/grain: {row}')
    checks['joined_rows_and_orphans']=row
    invalid=c.execute('SELECT count(*) FROM sales WHERE Quantity IS NULL OR UnitPrice IS NULL OR NetPrice IS NULL OR UnitCost IS NULL OR ExchangeRate IS NULL OR Quantity<=0 OR UnitPrice<0 OR NetPrice<0 OR UnitCost<0 OR NetPrice>UnitPrice OR ExchangeRate<=0 OR OrderDate IS NULL').fetchone()[0]
    require(invalid == 0, f'{invalid} invalid business rows')
    checks['invalid_business_rows']=invalid

    actual = c.execute('SELECT min(OrderDate)::DATE, max(OrderDate)::DATE, count(DISTINCT OrderKey), count(DISTINCT CustomerKey) FROM sales').fetchone()
    coverage = {'start': str(actual[0]), 'end': str(actual[1]), 'orders': actual[2], 'active_customer_keys': actual[3]}
    require(coverage == manifest.get('coverage'), 'manifest coverage mismatch')
    checks['coverage'] = coverage

    summary={}
    for year in [2024,2025]:
        row=c.execute('''SELECT count(*),count(DISTINCT OrderKey),sum(Quantity),sum(Quantity*UnitPrice),sum(Quantity*NetPrice),sum(Quantity*UnitCost),sum(Quantity*(UnitPrice-NetPrice)),sum(Quantity*(NetPrice-UnitCost)) FROM sales WHERE year(OrderDate)=?''',[year]).fetchone()
        keys=['line_items','orders','units','gross_sales_usd','net_sales_usd','cogs_usd','discounts_usd','gross_profit_usd']
        result=dict(zip(keys,row))
        require(result['gross_sales_usd']-result['discounts_usd'] == result['net_sales_usd'], f'{year}: sales identity')
        require(result['net_sales_usd']-result['cogs_usd'] == result['gross_profit_usd'], f'{year}: margin identity')
        result['gross_margin']=result['gross_profit_usd']/result['net_sales_usd']
        summary[year]=result

    reconciled=c.execute('''SELECT count(*),sum(r.Quantity*r.NetPrice),sum(r.Quantity*r.UnitCost) FROM orders o JOIN orderrows r USING(OrderKey) WHERE year(o.DT)=2025''').fetchone()
    require(reconciled == (summary[2025]['line_items'], summary[2025]['net_sales_usd'], summary[2025]['cogs_usd']), '2025: normalized vs sales mismatch')
    checks['orders_rows_vs_sales_2025_reconciled']=True
    checks['normalized_lineage'] = verify_lineage(c)

    fx_bad=c.execute('''SELECT count(*) FROM sales s LEFT JOIN currencyexchange fx ON fx.Date=s.OrderDate AND fx.FromCurrency='USD' AND fx.ToCurrency=s.CurrencyCode WHERE fx.Exchange IS NULL OR abs(fx.Exchange-s.ExchangeRate)>0.00001''').fetchone()[0]
    require(fx_bad == 0, f'{fx_bad} unmatched or different exchange rates')
    checks['unmatched_or_different_fx']=fx_bad

    # Independent row-by-row recomputation from the normalized order representation
    # for one complete month; Python Decimal does the arithmetic, not the summary SQL.
    rows=c.execute('''SELECT r.Quantity,r.NetPrice,r.UnitCost FROM orders o JOIN orderrows r USING(OrderKey) WHERE o.DT>='2025-01-01' AND o.DT<'2025-02-01' ''').fetchall()
    independent_net=sum((Decimal(q)*n for q,n,_ in rows),Decimal(0))
    independent_cost=sum((Decimal(q)*k for q,_,k in rows),Decimal(0))
    native=c.execute("SELECT sum(Quantity*NetPrice),sum(Quantity*UnitCost) FROM sales WHERE OrderDate>='2025-01-01' AND OrderDate<'2025-02-01'").fetchone()
    require((independent_net, independent_cost) == native, 'January 2025: independent Decimal reconciliation')
    checks['independent_decimal_reconciliation_jan_2025']={'rows':len(rows),'net_sales_usd':independent_net,'cogs_usd':independent_cost}

    store_keys=c.execute('SELECT StoreKey,StoreCode,Description,CountryCode FROM store ORDER BY StoreKey LIMIT 4').fetchall()
    online_keys=c.execute("SELECT StoreKey,StoreCode,Description,CountryCode FROM store WHERE StoreCode<0 OR lower(Description) LIKE '%online%'").fetchall()
    countries=c.execute('SELECT DISTINCT Country,CountryFull FROM customer ORDER BY 2').fetchall()
    categories=c.execute('SELECT DISTINCT CategoryName FROM product ORDER BY 1').fetchall()
    customer_versions=c.execute("SELECT count(*) FILTER(WHERE EndDT<'2099-01-01'),min(StartDT),max(EndDT) FROM customer").fetchone()
    report={'status':'passed','checks':checks,'year_summaries':summary,'store_keys_sample':store_keys,'online_store_keys':online_keys,'countries':countries,'categories':categories,'customer_version_dates':customer_versions,'currency_semantics':'Base prices and transaction costs are NOT multiplied by FX in the SQLBI generator. Consolidated metrics stay in base USD; source Engine.cs lines 272-277 and 516-532.'}
    return report


def _write_report(path, report):
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as out:
        temporary = Path(out.name)
        try:
            json.dump(report, out, indent=2, default=str)
            out.write("\n")
        except BaseException:
            out.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def verify_source(data_dir=DEFAULT_DATA, output_dir=DEFAULT_OUTPUT):
    """Persist only this run's status; never turn an earlier pass into a new result."""
    data_dir, output_dir = Path(data_dir), Path(output_dir)
    require(not output_dir.resolve().is_relative_to((ROOT / "outputs" / "verification").resolve()),
            "historical verification reports are immutable; choose another --output-dir")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "source-checks.json"
    _write_report(path, {"status": "running"})
    try:
        manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
        with duckdb.connect() as connection:
            report = reconcile(connection, data_dir, manifest)
    except Exception as error:
        _write_report(path, {"status": "failed", "error": str(error)})
        raise
    _write_report(path, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    report = verify_source(args.data_dir, args.output_dir)
    print(json.dumps({"status": report["status"], "checks": len(report["checks"]),
                      "summary": report["year_summaries"]}, default=str))


if __name__ == "__main__":
    main()
