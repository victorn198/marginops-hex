"""Run the independent checks into a fresh folder; never regenerate the tracked evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile, mkdtemp

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "outputs" / "local"
REFERENCE = ROOT / "outputs" / "verification"
STEPS = (("verify_source.py", "source-checks.json"), ("verify_decisions.py", "decision-checks.json"))


def check_destination(folder: Path) -> Path:
    folder = folder.resolve()
    if folder.is_relative_to(ROOT) and not folder.is_relative_to(LOCAL):
        raise ValueError("Dentro do repositório, use somente outputs/local/ para novas verificações.")
    return folder


def write_json(path: Path, payload: dict) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        json.dump(payload, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
    Path(tmp.name).replace(path)


def at(report: dict, fields: tuple[str | int, ...]):
    value = report
    for key in fields:
        value = value[key]
    return value


def require_close(actual, expected, tolerance: str, label: str) -> None:
    try:
        a, b, limit = (Decimal(str(x)) for x in (actual, expected, tolerance))
        matches = a.is_finite() and b.is_finite() and abs(a - b) <= limit
    except (ValueError, InvalidOperation):
        matches = False
    if not matches:
        raise ValueError(f"{label}: obtido {actual}, referência {expected}, tolerância {tolerance}")


def verify_added_evidence(name: str, fresh: dict, reference: dict) -> None:
    """Require complete new checks without presenting historical reports as fresh receipts."""
    if name == "source-checks.json":
        lineage = fresh["checks"]["normalized_lineage"]
        require_close(lineage["checked_order_lines"], reference["checks"]["sales_source_rows"], "0", "lineage.rows")
        for key in ("unmatched_sales_lines", "unmatched_normalized_lines", "header_mismatches",
                    "dimension_mismatches", "measure_mismatches", "rows_without_order", "orders_without_rows"):
            require_close(lineage[key], 0, "0", "lineage." + key)
        return
    co = fresh["cohort_reference"]
    rows = co["cohorts"]
    if co["cutoff"] != "2025-12-31" or [row["cohort_year"] for row in rows] != list(range(2016, 2026)):
        raise ValueError("Coortes incompletas ou com data de corte divergente do snapshot.")
    recent = rows[-1]
    if (recent["mature_365d"] is not False or recent["repurchase_365d"] is not None
            or recent["repeat_customers_365d"] is not None or recent["customers"] != 731
            or recent["repeat_customers_as_of"] != 127):
        raise ValueError("A coorte de 2025 exige 731 clientes, 127 recompras observadas e taxa de 365 dias indisponível.")
    windows = fresh["forecast_reference"]["historical_windows"]
    bounds = [(w["first_test_week"], w["last_test_week"]) for w in windows]
    expected = [("2024-08-12", "2025-01-20"), ("2025-01-27", "2025-07-07"), ("2025-07-14", "2025-12-22")]
    if bounds != expected:
        raise ValueError("A previsão precisa medir os três blocos históricos consecutivos.")
    for window in windows:
        for model in ("seasonal_naive_52w", "ridge_recursive"):
            score = window["scores"][model]
            if (score["origins"], score["weeks_tested"]) != (6, 24):
                raise ValueError("Cobertura de validação da previsão incompleta.")
            for metric in ("wape", "mae_usd"):
                v = Decimal(str(score[metric]))
                if not v.is_finite() or v < 0:
                    raise ValueError(f"{model}: {metric} inválido no bloco de validação")
    for model in ("seasonal_naive_52w", "ridge_recursive"):
        for metric, tol in (("wape", "0.00000001"), ("mae_usd", "0.01")):
            require_close(windows[-1]["scores"][model][metric],
                          reference["forecast_reference"]["scores"][model][metric], tol, model + "." + metric)


def compare_headlines(name: str, fresh: dict, reference: dict) -> None:
    """Bounded business checkpoints. Do not compare float reports byte-for-byte."""
    if fresh.get("status") != "passed":
        raise ValueError(f"{name}: faltou status passed no resultado desta execução")
    verify_added_evidence(name, fresh, reference)
    fields = []
    if name == "source-checks.json":
        for year in ("2024", "2025"):
            for key in ("line_items", "orders", "units"):
                fields.append((("year_summaries", year, key), "0"))
            fields.append((("year_summaries", year, "gross_margin"), "0.00000001"))
            for key in ("gross_sales_usd", "net_sales_usd", "cogs_usd", "gross_profit_usd", "discounts_usd"):
                fields.append((("year_summaries", year, key), "0.01"))
    else:
        fields.append((("decomposition", "revenue_delta_usd"), "0.01"))
        for driver in ("volume", "mix", "price"):
            fields.append((("decomposition", "effects_usd", driver), "0.01"))
        for i in (0, 1, 2):
            for parameter in ("additional_discount_pct", "cost_inflation_pct", "assumed_volume_uplift_pct"):
                fields.append((("scenario_cases", i, parameter), "0"))
            for key in ("net_sales_usd", "cogs_usd", "gross_profit_usd"):
                fields.append((("scenario_cases", i, key), "0.01"))
            fields.extend([(("scenario_cases", i, "delta_gross_profit_usd"), "0.01"),
                           (("scenario_cases", i, "required_volume_uplift"), "0.00000001")])
        for model in ("seasonal_naive_52w", "ridge_recursive"):
            fields.append((("forecast_reference", "scores", model, "wape"), "0.00000001"))
            fields.append((("forecast_reference", "scores", model, "mae_usd"), "0.01"))
        if at(fresh, ("forecast_reference", "best_on_historical_wape")) != at(reference, ("forecast_reference", "best_on_historical_wape")):
            raise ValueError("O vencedor mudou no bloco temporal histórico fixado.")
    for path, tol in fields:
        require_close(at(fresh, path), at(reference, path), tol, ".".join(map(str, path)))


def run(folder: Path, *, runner=subprocess.run) -> int:
    folder = check_destination(folder)
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    output = Path(mkdtemp(prefix=now.strftime("%Y%m%dT%H%M%SZ-"), dir=folder))
    receipt = {"status": "running", "started_utc": now.isoformat(), "run": output.name, "reports": []}
    index = folder / "last-run.json"
    write_json(index, receipt)
    try:
        receipt["environment"] = {"python": sys.version.split()[0], **{k: version(k) for k in ("duckdb", "numpy", "pandas")}}
        for script, report_name in STEPS:
            receipt["step"] = script
            runner([sys.executable, *(["-O"] if sys.flags.optimize else []), str(ROOT / "tools" / script), "--output-dir", str(output)], cwd=ROOT, check=True)
            report = json.loads((output / report_name).read_text(encoding="utf-8"))
            reference = json.loads((REFERENCE / report_name).read_text(encoding="utf-8"))
            compare_headlines(report_name, report, reference)
            receipt["reports"].append(report_name)
        receipt["status"] = "passed"
    except (OSError, KeyError, IndexError, ValueError, TypeError, InvalidOperation, subprocess.CalledProcessError, ImportError) as exc:
        receipt["status"] = "failed"
        print(f"Falha na verificação: {exc}", file=sys.stderr)
    finally:
        # A partial/interrupted run must never leave a 'passed' receipt.
        if receipt["status"] == "running":
            receipt["status"] = "interrupted"
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(output / "run.json", receipt)
        write_json(index, receipt)
    print(f"{receipt['status']}: {output}")
    return 0 if receipt["status"] == "passed" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=LOCAL / "verification", help="Raiz para execuções; cada resultado recebe pasta própria.")
    args = parser.parse_args()
    try:
        return run(args.output_dir)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
