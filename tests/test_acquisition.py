import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import prepare_source as acq


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.space = TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base = Path(self.space.name)
        self.archive = self.base / "fixture.7z"
        self.archive.write_bytes(b"local test fixture; extraction is mocked")
        self.output = self.base / "prepared"
        # The production CLI does not accept a user-provided checksum.
        self.patch_value("ARCHIVE_BYTES", self.archive.stat().st_size)
        self.patch_value("ARCHIVE_SHA256", hashlib.sha256(self.archive.read_bytes()).hexdigest())
        lines = "".join(f'{hashlib.sha256(n.encode()).hexdigest()}  {n}\n' for n in sorted(acq.expected_names()))
        self.patch_value("MEMBERS_SHA256", hashlib.sha256(lines.encode()).hexdigest())

    def patch_value(self, key, val):
        p = patch.object(acq, key, val)
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def extract_fixture(_archive, dest):
        for name in acq.expected_names():
            (dest / name).write_bytes(name.encode())

    def test_bad_checksum_stops_before_extractor(self):
        self.patch_value("ARCHIVE_SHA256", "0" * 64)
        with patch.object(acq, "extract_archive") as extract, self.assertRaisesRegex(ValueError, "SHA-256"):
            acq.prepare(self.archive, self.output)
        extract.assert_not_called()
        self.assertEqual(set(self.base.iterdir()), {self.archive})

    def test_partial_extraction_is_discarded_never_reused(self):
        def interrupted(_archive, dest):
            (dest / "sales.parquet").write_bytes(b"incomplete")
            raise RuntimeError("simulated interruption")
        with patch.object(acq, "extract_archive", side_effect=interrupted), self.assertRaisesRegex(RuntimeError, "interruption"):
            acq.prepare(self.archive, self.output)
        self.assertEqual(set(self.base.iterdir()), {self.archive})
        with patch.object(acq, "extract_archive", side_effect=self.extract_fixture):
            acq.prepare(self.archive, self.output)
        saved = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(set(saved["files"]), acq.expected_names())
        self.assertEqual(saved["sha256"], acq.ARCHIVE_SHA256)
        with patch.object(acq, "extract_archive") as extract, self.assertRaises(FileExistsError):
            acq.prepare(self.archive, self.output)
        extract.assert_not_called()

    def test_bad_member_list_rejected_before_extraction(self):
        names = sorted(acq.expected_names()) + ["notes.parquet"]
        listing = Mock(stdout="\r\n".join("Path = " + n for n in names))
        with patch.object(acq, "find_7zip", return_value="7z"), patch.object(acq.subprocess, "run", return_value=listing) as run:
            with self.assertRaisesRegex(ValueError, "inventory"):
                acq.extract_archive(self.archive, self.output)
        self.assertEqual(run.call_count, 1)

    def test_refuses_writing_inside_tracked_data(self):
        with self.assertRaisesRegex(ValueError, "stage only"):
            acq.prepare(self.archive, acq.ROOT / "data/published/candidate")

    def test_uses_portable_executable(self):
        with patch.object(acq.shutil, "which", side_effect=lambda n: "/bin/example" if n == "7zz" else None):
            self.assertEqual(acq.find_7zip(), "/bin/example")
