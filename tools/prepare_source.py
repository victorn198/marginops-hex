"""Prepare the checksum-pinned Contoso archive in a fresh local directory."""
import argparse
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import urllib.request

if __package__:
    from .snapshot_contract import TABLE_COLUMNS, file_sha256
else:
    from snapshot_contract import TABLE_COLUMNS, file_sha256

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data/source/prepared"
SOURCE_PAGE = "https://github.com/sql-bi/Contoso-Data-Generator-V2-Data/releases/tag/ready-to-use-data"
ARCHIVE_NAME = "parquet-1m.7z"
URL = SOURCE_PAGE.replace("/tag/", "/download/") + "/" + ARCHIVE_NAME
# SQLBI release asset 295610118, 2025-09-21. Verify before calling any extractor.
ARCHIVE_SHA256 = "bd145ebd7048435207cc981991712a2a13d1d4711840d46dda9c3cb44dae81ae"
ARCHIVE_BYTES = 66_012_150
# sha256sum of the sorted '<sha256>  <member>\n' lines from that verified release.
# Publisher can then verify extracted content independently of its editable local manifest.
MEMBERS_SHA256 = "0090468a5d436a2ca35b5ced32cc07fe786712f07b0900558d62128d42852d59"


def check_member_hashes(records):
    lines = "".join(f'{records[name]["sha256"]}  {name}\n' for name in sorted(records))
    if hashlib.sha256(lines.encode("ascii")).hexdigest() != MEMBERS_SHA256:
        raise ValueError("Extracted member hashes do not match the pinned release")


@contextmanager
def fresh_directory(target, local_root):
    """Publish a complete sibling directory once; never replace an existing result."""
    target = Path(target)
    if target.is_symlink():
        raise ValueError("Destination must not be a symbolic link")
    target = target.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(local_root.resolve()):
        raise ValueError(f"Inside this repository, stage only below {local_root.relative_to(ROOT)}")
    if target == local_root.resolve():
        raise ValueError("Choose a new child directory, not the staging root")
    if target.exists():
        raise FileExistsError(f"Destination already exists; choose a new directory: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".marginops-", dir=target.parent) as tmp:
        stage = Path(tmp) / "candidate"
        stage.mkdir()
        yield stage
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Destination appeared during staging: {target}")
        stage.rename(target)


def find_7zip():
    for name in ("7zz", "7z"):
        binary = shutil.which(name)
        if binary:
            return binary
    if os.name == "nt":
        for variable in ("ProgramFiles", "ProgramFiles(x86)"):
            folder = os.environ.get(variable)
            if folder and (path := Path(folder) / "7-Zip" / "7z.exe").is_file():
                return str(path)
    raise FileNotFoundError("Install 7-Zip (7zz or 7z) and put it on PATH")


def expected_names():
    return {name + ".parquet" for name in TABLE_COLUMNS}


def extract_archive(archive, output):
    binary = find_7zip()
    listing = subprocess.run(
        [binary, "l", "-slt", "-ba", "-sccUTF-8", str(archive)],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    names = [line.removeprefix("Path = ") for line in listing.splitlines() if line.startswith("Path = ")]
    if len(names) != len(expected_names()) or set(names) != expected_names():
        raise ValueError("Archive inventory differs from the eight reviewed, flat Parquet members")
    # e flattens paths; membership and digest have already been checked.
    subprocess.run([binary, "e", "-y", "-bso0", "-bsp0", "-o" + str(output),
                    str(archive), *sorted(expected_names())], check=True)


def prepare(source_archive=None, output=DEFAULT_SOURCE):
    with fresh_directory(output, ROOT / "data/source") as stage:
        archive = stage / ARCHIVE_NAME
        stream = Path(source_archive).open("rb") if source_archive is not None else urllib.request.urlopen(URL, timeout=90)
        with stream as src, archive.open("xb") as dest:
            size = 0
            while chunk := src.read(1024 * 1024):
                size += len(chunk)
                if size > ARCHIVE_BYTES:
                    raise ValueError("Archive exceeds the pinned release size")
                dest.write(chunk)
        if size != ARCHIVE_BYTES or file_sha256(archive) != ARCHIVE_SHA256:
            raise ValueError("Archive size or SHA-256 does not match the pinned SQLBI release")

        extracted = stage / "extracted"
        extracted.mkdir()
        extract_archive(archive, extracted)
        found = {p.name for p in extracted.iterdir()}
        if found != expected_names():
            raise ValueError("Extracted files differ from the eight reviewed tables")
        files = {}
        for name in sorted(found):
            path = extracted / name
            if path.is_symlink() or not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Expected a nonempty regular file: {name}")
            files[name] = {"bytes": path.stat().st_size, "sha256": file_sha256(path)}
        check_member_hashes(files)
        manifest = {"source": URL, "source_page": SOURCE_PAGE, "license": "MIT", "synthetic": True,
                    "sha256": ARCHIVE_SHA256, "files": files}
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return Path(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use this local release archive instead of downloading")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_SOURCE, help="New local directory (must not exist)")
    args = parser.parse_args()
    print(f"Prepared local source: {prepare(args.archive, args.output_dir)}")


if __name__ == "__main__":
    main()
