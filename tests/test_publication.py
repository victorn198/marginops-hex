import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import duckdb

from tools import prepare_source as acq
from tools import publish_dataset as pub


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.space = TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base = Path(self.space.name)
        self.source = self.base / "prepared"
        self.raw = self.source / "extracted"
        self.raw.mkdir(parents=True)
        self.out = self.base / "candidate"
        (self.source / acq.ARCHIVE_NAME).write_bytes(b"test release")
        self.patch_value("ARCHIVE_BYTES", len(b"test release"))
        self.patch_value("ARCHIVE_SHA256", hashlib.sha256(b"test release").hexdigest())
        with duckdb.connect() as con:
            for name, columns in pub.TABLE_COLUMNS.items():
                fields = []
                for col in columns:
                    value = "DATE '2025-10-01'" if col == "OrderDate" else "1"
                    fields.append(f'{value} AS "{col}"')
                if name == "customer":
                    fields.append("'omitted' AS \"FixtureIdentity\"")
                con.sql("SELECT " + ", ".join(fields)).write_parquet(str(self.raw / (name + ".parquet")))
        self.record_members(pin=True)

    def patch_value(self, key, val):
        p = patch.object(acq, key, val)
        p.start()
        self.addCleanup(p.stop)

    def record_members(self, pin):
        records = {p.name: {"bytes": p.stat().st_size, "sha256": acq.file_sha256(p)} for p in self.raw.iterdir()}
        lines = "".join(f'{records[n]["sha256"]}  {n}\n' for n in sorted(records))
        if pin:
            self.patch_value("MEMBERS_SHA256", hashlib.sha256(lines.encode()).hexdigest())
        (self.source / "manifest.json").write_text(json.dumps(
            {"source": acq.URL, "sha256": acq.ARCHIVE_SHA256, "files": records}
        ))

    def test_stage_checks_all_eight_tables_and_omits_identity(self):
        pub.stage_publication(self.source, self.out)
        self.assertEqual({p.name for p in self.out.iterdir()}, acq.expected_names() | {"manifest.json", "DATA_LICENSE"})
        self.assertEqual((self.out / "DATA_LICENSE").read_bytes(), (pub.ROOT / "DATA_LICENSE").read_bytes())
        manifest = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(manifest["coverage"], {"start": "2025-10-01", "end": "2025-10-01", "orders": 1, "active_customer_keys": 1})
        with duckdb.connect() as con:
            counts = pub.verify_snapshot(con, self.out, manifest)
            self.assertEqual(set(counts.values()), {1})
            self.assertNotIn("FixtureIdentity", con.table("customer").columns)
        with self.assertRaises(FileExistsError):
            pub.stage_publication(self.source, self.out)

    def test_edited_member_and_manifest_still_do_not_match_archive(self):
        (self.raw / "store.parquet").write_bytes(b"changed fixture")
        self.record_members(pin=False)
        with self.assertRaisesRegex(ValueError, "member hashes"):
            pub.stage_publication(self.source, self.out)
        self.assertEqual(set(self.base.iterdir()), {self.source})

    def test_new_or_missing_table_fails_closed(self):
        (self.raw / "notes.parquet").write_bytes(b"fixture")
        with self.assertRaisesRegex(ValueError, "expected tables"):
            pub.stage_publication(self.source, self.out)
        self.assertFalse(self.out.exists())
        (self.raw / "notes.parquet").unlink()
        (self.raw / "date.parquet").unlink()
        with self.assertRaisesRegex(ValueError, "expected tables"):
            pub.stage_publication(self.source, self.out)
        self.assertFalse(self.out.exists())

    def test_unreviewed_non_customer_column_not_published(self):
        store = self.raw / "store.parquet"
        changed = self.base / "other.parquet"
        with duckdb.connect() as con:
            con.read_parquet(str(store)).project("*, 0 as FixtureExtra").write_parquet(str(changed))
        changed.replace(store)
        self.record_members(pin=True)
        with self.assertRaisesRegex(ValueError, "unexpected source schema"):
            pub.stage_publication(self.source, self.out)
        self.assertEqual(set(self.base.iterdir()), {self.source})

    def test_failed_validation_disposes_staging(self):
        original = self.base / "previous"
        original.mkdir()
        (original / "proof").write_text("original")
        with patch.object(pub, "verify_snapshot", side_effect=ValueError("fixture checkpoint")):
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                pub.stage_publication(self.source, self.out)
        self.assertEqual({p.name for p in self.base.iterdir()}, {"previous", "prepared"})
        self.assertEqual((original / "proof").read_text(), "original")

    def test_never_stages_into_the_published_snapshot_or_source(self):
        with self.assertRaisesRegex(ValueError, "stage only"):
            pub.stage_publication(self.source, pub.ROOT / "data/published")
        with self.assertRaisesRegex(ValueError, "outside its input"):
            pub.stage_publication(self.source, self.raw / "another")
