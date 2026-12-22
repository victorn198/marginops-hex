"""Build a local publication candidate. Does not update Git, Hex or data/published."""
import argparse
import json
from pathlib import Path
import shutil

import duckdb

if __package__:
    from . import prepare_source as acquisition
    from .snapshot_contract import TABLE_COLUMNS, file_sha256, verify_snapshot
else:
    import prepare_source as acquisition
    from snapshot_contract import TABLE_COLUMNS, file_sha256, verify_snapshot

ROOT = acquisition.ROOT
DEFAULT_TARGET = ROOT / "outputs/local/publication-candidate"


def validate_source(source):
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    archive = source / acquisition.ARCHIVE_NAME
    if (manifest.get("source") != acquisition.URL or manifest.get("sha256") != acquisition.ARCHIVE_SHA256
            or archive.is_symlink() or not archive.is_file() or archive.stat().st_size != acquisition.ARCHIVE_BYTES
            or file_sha256(archive) != acquisition.ARCHIVE_SHA256):
        raise ValueError("Prepared source does not match the pinned archive; run prepare_source.py")
    extracted = source / "extracted"
    names = acquisition.expected_names()
    records = manifest.get("files", {})
    if (extracted.is_symlink() or not extracted.is_dir() or {p.name for p in extracted.iterdir()} != names
            or not isinstance(records, dict) or set(records) != names):
        raise ValueError("Prepared source does not have exactly the eight expected tables")
    for name in sorted(names):
        entry = records[name]
        path = extracted / name
        if (not isinstance(entry, dict) or path.is_symlink() or not path.is_file()
                or path.stat().st_size != entry.get("bytes") or file_sha256(path) != entry.get("sha256")):
            raise ValueError(f"Prepared member differs from acquisition manifest: {name}")
    acquisition.check_member_hashes(records)
    return extracted


def stage_publication(source=acquisition.DEFAULT_SOURCE, output=DEFAULT_TARGET):
    source = Path(source).resolve()
    output = Path(output)
    if output.resolve().is_relative_to(source):
        raise ValueError("Place the publication candidate outside its input directory")
    with acquisition.fresh_directory(output, ROOT / "outputs/local") as stage:
        extracted = validate_source(source)
        manifest = {"dataset": "SQLBI Contoso 1M", "synthetic": True, "license": "MIT",
                    "source": acquisition.SOURCE_PAGE, "source_archive_sha256": acquisition.ARCHIVE_SHA256,
                    "tables": {}}
        with duckdb.connect() as con:
            for name, columns in TABLE_COLUMNS.items():
                filename = name + ".parquet"
                rel = con.read_parquet(str(extracted / filename))
                # Customer intentionally has additional fictional identity/address fields upstream.
                # No unreviewed field is ever exported, even when it appears in another raw table.
                if not set(columns).issubset(rel.columns) or (name != "customer" and set(rel.columns) != set(columns)):
                    raise ValueError(f"{name}: unexpected source schema; review before publishing")
                projection = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
                dest = stage / filename
                rel.project(projection).write_parquet(str(dest), compression="zstd")
                published = con.read_parquet(str(dest))
                manifest["tables"][name] = {
                    "file": filename, "rows": published.count("*").fetchall()[0][0],
                    "bytes": dest.stat().st_size, "sha256": file_sha256(dest), "columns": list(published.columns),
                }
            verify_snapshot(con, stage, manifest)
            start, end, orders, customers = con.sql(
                "SELECT min(OrderDate)::DATE, max(OrderDate)::DATE, count(DISTINCT OrderKey), "
                "count(DISTINCT CustomerKey) FROM sales"
            ).fetchall()[0]
            if start is None or end is None:
                raise ValueError("Cannot establish coverage: sales is empty")
            manifest["coverage"] = {"start": str(start), "end": str(end), "orders": orders,
                                    "active_customer_keys": customers}
        manifest["customer_projection"] = "Unneeded identity and address-like columns removed, although upstream customers are fictional."
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        # Preserve the repository's reviewed SQLBI MIT attribution, even when run offline.
        shutil.copyfile(ROOT / "DATA_LICENSE", stage / "DATA_LICENSE")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=acquisition.DEFAULT_SOURCE, help="Directory produced by prepare_source.py")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_TARGET, help="New local directory (must not exist)")
    args = parser.parse_args()
    print(f"Validated local candidate: {stage_publication(args.source_dir, args.output_dir)}")


if __name__ == "__main__":
    main()
