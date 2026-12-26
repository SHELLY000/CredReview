#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Regenerate src/credreview/examples/south_german_subset.csv from the UCI source.

The extract follows the field policy documented in src/credreview/examples/
DATA_LICENSE.md: keep all 1,000 rows in source order, assign sequential
synthetic IDs, retain and rename laufkont, laufzeit, hoehe, rate and kredit,
and drop every remaining field.

Checksum policy (both anchors live in this file on purpose):
  * ARCHIVE_SHA256  — the UCI distribution archive must match exactly.
  * BUNDLED_CSV_SHA256 — the regenerated extract must reproduce the bundled
    south_german_subset.csv byte for byte.

Usage:
    python scripts/extract_south_german.py                  # download + verify
    python scripts/extract_south_german.py --archive south+german+credit.zip
    python scripts/extract_south_german.py --output /tmp/south_german_subset.csv

Network note: without --archive the script downloads the UCI archive (about
50 kB). The derivation and both checksums are self-contained, so the script
also runs fully offline wherever a copy of the archive is available.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
from pathlib import Path
import sys
import urllib.request
import zipfile

UCI_URL = "https://archive.ics.uci.edu/static/public/522/south+german+credit.zip"
ARCHIVE_SHA256 = "0b40d40eb7321693d559e247a556f88a6cc8df8489c3cb2ae084db7592584551"
BUNDLED_CSV_SHA256 = "edc709e2ee2e501de99f4710a8690342bdf270d6fc84740c17ee3e2bf32d2b42"
MEMBER = "SouthGermanCredit.asc"
# Field policy from DATA_LICENSE.md: keep and rename these five source columns.
KEEP = (("laufkont", "account_status"), ("laufzeit", "duration_months"),
        ("hoehe", "transformed_amount"), ("rate", "installment_band"),
        ("kredit", "original_label"))
FIELDS = ["row_id", *[target for _, target in KEEP]]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_archive(path: Path | None) -> bytes:
    if path is None:
        print(f"Downloading {UCI_URL} ...")
        with urllib.request.urlopen(UCI_URL, timeout=120) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    digest = sha256(data)
    if digest != ARCHIVE_SHA256:
        raise SystemExit(f"Archive SHA-256 mismatch: expected {ARCHIVE_SHA256}, got {digest}")
    print(f"Archive verified: SHA-256 {digest}")
    return data


def derive(archive: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        text = bundle.read(MEMBER).decode("utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    header = lines[0].split()
    index = [header.index(source) for source, _ in KEEP]
    rows = [line.split() for line in lines[1:]]
    if len(rows) != 1000:
        raise SystemExit(f"Expected 1000 source rows, found {len(rows)}")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(FIELDS)
    for number, row in enumerate(rows, start=1):
        writer.writerow([f"SGC-{number:04d}", *(row[i] for i in index)])
    return buffer.getvalue().encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=Path,
                        help="Local copy of south+german+credit.zip (skips the download)")
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parents[1] / "src" / "credreview" / "examples"
                                / "south_german_subset.csv",
                        help="Destination CSV (default: the bundled extract)")
    args = parser.parse_args()
    data = derive(load_archive(args.archive))
    digest = sha256(data)
    args.output.write_bytes(data)
    print(f"Wrote {args.output} ({len(data)} bytes, SHA-256 {digest})")
    if digest != BUNDLED_CSV_SHA256:
        raise SystemExit(f"Output SHA-256 mismatch: expected {BUNDLED_CSV_SHA256}, got {digest}")
    print(f"Output verified against bundled_csv_sha256 {BUNDLED_CSV_SHA256}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
