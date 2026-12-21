"""Small generated Parquets and negative controls; no acquisition, Hex or network."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import duckdb

from tools.snapshot_contract import TABLE_COLUMNS, file_sha256, verify_snapshot
from tools.verify_source import DEFAULT_OUTPUT, ROOT, verify_source


class SnapshotContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # An apostrophe in a real installation path must not break DuckDB loading.
        self.folder = Path(self.tmp.name) / "Victor's snapshot"
        self.folder.mkdir()
        self.con = duckdb.connect()
        self.addCleanup(self.con.close)
        self.manifest = {"tables": {}}
        for name, columns in TABLE_COLUMNS.items():
            self.manifest["tables"][name] = self.write_table(name, columns)

    def write_table(self, name, columns):
        path = self.folder / (name + ".parquet")
        columns = tuple(columns)
        fields = ", ".join(f'1 AS "{column}"' for column in columns)
        self.con.sql(f"SELECT {fields}").write_parquet(str(path))
        return {"file": path.name, "bytes": path.stat().st_size,
                "sha256": file_sha256(path), "rows": 1, "columns": list(columns)}

    def check(self, manifest=None):
        return verify_snapshot(self.con, self.folder, self.manifest if manifest is None else manifest)

    def test_accepts_exact_tables_and_registers_views(self):
        self.assertEqual(len(self.check()), 8)
        for name in TABLE_COLUMNS:
            self.assertEqual(self.con.table(name).columns, list(TABLE_COLUMNS[name]))

    def test_manifest_inventory_including_otherwise_unused_date(self):
        for extra in (False, True):
            with self.subTest(extra=extra):
                data = copy.deepcopy(self.manifest)
                if extra:
                    data["tables"]["unexpected"] = {}
                else:
                    data["tables"].pop("date")
                with self.assertRaisesRegex(ValueError, "manifest table set"):
                    self.check(data)

    def test_physical_inventory(self):
        rogue = self.folder / "extra.PARQUET"
        rogue.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Parquet file set"):
            self.check()
        rogue.unlink()
        (self.folder / "date.parquet").unlink()
        with self.assertRaisesRegex(ValueError, "Parquet file set"):
            self.check()

    def test_metadata_must_match_bytes_schema_rows_hash_and_filename(self):
        for field, bad, expected in [
            ("bytes", 1, "byte size"), ("rows", True, "row count"),
            ("rows", 99, "row count"), ("sha256", "0" * 64, "SHA-256"),
            ("columns", ["wrong"], "manifest columns"), ("file", "../sales.parquet", "filename"),
        ]:
            with self.subTest(field=field, bad=bad):
                data = copy.deepcopy(self.manifest)
                data["tables"]["sales"][field] = bad
                with self.assertRaisesRegex(ValueError, expected):
                    self.check(data)

    def test_physical_schema_independent_of_manifest(self):
        # Changing the schema AND updating size/hash cannot bypass the fixed contract.
        physical = self.write_table("customer", reversed(TABLE_COLUMNS["customer"]))
        self.manifest["tables"]["customer"].update(bytes=physical["bytes"], sha256=physical["sha256"])
        with self.assertRaisesRegex(ValueError, "physical columns or order"):
            self.check()

    def test_same_negative_result_in_optimized_python_and_both_entrypoints(self):
        bad_date = copy.deepcopy(self.manifest)
        bad_date["tables"].pop("date")
        wrong_hash = copy.deepcopy(self.manifest)
        wrong_hash["tables"]["product"]["sha256"] = "0" * 64
        for manifest, diagnostic in [(bad_date, "manifest table set"), (wrong_hash, "SHA-256")]:
            (self.folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            for flags in (["tools/verify_source.py"], ["-O", "-m", "tools.verify_source"]):
                with self.subTest(flags=flags, diagnostic=diagnostic):
                    out = self.folder / "out"
                    out.mkdir(exist_ok=True)
                    (out / "source-checks.json").write_text('{"status":"passed"}')
                    run = subprocess.run([sys.executable, *flags, "--data-dir", str(self.folder),
                                          "--output-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn(diagnostic, run.stderr)
                    self.assertEqual(json.loads((out / "source-checks.json").read_text())["status"], "failed")

    def test_never_writes_historical_reports(self):
        self.assertEqual(DEFAULT_OUTPUT, ROOT / "outputs/local/verification")
        with self.assertRaisesRegex(ValueError, "immutable"):
            verify_source(self.folder, ROOT / "outputs/verification/arbitrary")
