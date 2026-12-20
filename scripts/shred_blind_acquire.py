#!/usr/bin/env python3
"""Fetch LSU's DocDataset and expose only real-puzzle fragments for a blind run.

The source ZIP intentionally remains intact under data/raw.  This command extracts
only numbered PNG fragments from real1_27, real2_56, and real3_39.  It does not
extract order.txt, the archive's answer key, raw photographs, masks, or gt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data/raw/new/shred-blind"
URL = "https://www.ece.lsu.edu/xinli/DocReassembly/data/DocDataset.zip"
CASES = ("real1_27", "real2_56", "real3_39")
PNG = re.compile(r"^DocDataset/stripes/(real[123]_\d+)/(\d+)\.png$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="redownload the source ZIP")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    inputs = DEST / "inputs"
    if inputs.exists():
        raise FileExistsError("Existing fragment inputs are preserved. Use a separate clean checkout for a fresh acquisition.")
    archive = DEST / "DocDataset.zip"
    if args.refresh or not archive.exists():
        tmp = archive.with_suffix(".zip.part")
        with urllib.request.urlopen(URL) as response, tmp.open("wb") as target:
            shutil.copyfileobj(response, target)
        tmp.replace(archive)

    # The answer key is deliberately not materialized in inputs/.  File names are
    # inspected only to select the three documented puzzle directories.
    counts: dict[str, int] = {case: 0 for case in CASES}
    files: dict[str, list[dict[str, str | int]]] = {case: [] for case in CASES}
    with zipfile.ZipFile(archive) as source:
        for member in source.infolist():
            match = PNG.fullmatch(member.filename)
            if not match:
                continue
            case, number = match.groups()
            output = inputs / case / f"{number}.png"
            output.parent.mkdir(parents=True, exist_ok=True)
            with source.open(member) as raw, output.open("wb") as target:
                shutil.copyfileobj(raw, target)
            counts[case] += 1
            files[case].append({"file": str(output.relative_to(DEST)), "sha256": sha256(output)})

    manifest = {
        "source_url": URL,
        "archive": archive.name,
        "archive_sha256": sha256(archive),
        "purpose": "Blind reconstruction input; answer keys, raw photos, masks, and gt were not extracted.",
        "cases": counts,
        "files": files,
    }
    (DEST / "acquisition.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"archive_sha256": manifest["archive_sha256"], "cases": counts}, indent=2))


if __name__ == "__main__":
    main()
