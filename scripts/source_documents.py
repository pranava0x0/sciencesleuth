"""Write the readable list of saved source documents from register.json, and check the saved copies.

Usage: python3 scripts/source_documents.py          write data/evidence/source-documents/README.md
       python3 scripts/source_documents.py --check  verify the list and every saved copy
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/evidence/source-documents"
PUBLIC_URL = "https://github.com/pranava0x0/sciencesleuth/blob/main/data/evidence/source-documents/README.md"
INTRO = """# Where the source documents come from

Each document below was public when it was saved. For each one you get the publisher's link, directions in case the link moves, and a copy where one can be shared.

- **Checksum of the original** is the SHA-256 of the file as the publisher served it. Download it from the publisher and compare to confirm you have the same file.
- **Copy checksum** identifies the exact reviewed file here. A matching hash alone cannot establish that a redaction is complete. Some search responses have matching original and copy hashes even when the filename includes `masked`. A filename alone cannot establish what changed.
- `register.json` holds the same list for programs, with checksums of the copies.

The [reviewed copy list](../reviewed-documents.json) identifies the exact files covered by the privacy review. A directory named `original` can contain a masked copy. The checksums below distinguish the two versions. Missing publisher checksums remain unknown.

This file is written by `scripts/source_documents.py`. Edit `register.json`, not this page.
"""


def load():
    return json.loads((FOLDER / "register.json").read_text())


def render(register):
    lines = [INTRO.rstrip()]
    group = None
    for item in register["documents"]:
        if item["group"] != group:
            group = item["group"]
            lines += ["", f"## {group}"]
        lines += ["", f"### {item['title']}", "", f"- **Publisher:** [{item['publisher']}]({item['url']})",
                  f"- **How to find it:** {item['directions']}"]
        if "request" in item:
            lines.append(f"- **Request sent (POST):** `{json.dumps(item['request'])}`")
        if item.get("copy"):
            depth = "../../../" + item["copy"]
            lines.append(f"- **Copy here:** [{Path(item['copy']).name}]({depth})")
            lines.append(f"- **Checksum of this copy:** `{item['copy_sha256']}`")
            if item.get("prior_copy_sha256"):
                lines.append(f"- **Earlier copy before repair:** `{item['prior_copy_sha256']}`")
            if item.get("transformation"):
                lines.append(f"- {item['transformation']}")
        if item["original_sha256"]:
            lines.append(f"- **Checksum of the original:** `{item['original_sha256']}`")
        if item.get("note"):
            lines.append(f"- **Note:** {item['note']}")
    return "\n".join(lines) + "\n"


def problems(register):
    """Copies that are missing or do not match their recorded checksum."""
    found = []
    reviewed = json.loads((FOLDER.parent / "reviewed-documents.json").read_text())["files"]
    for item in register["documents"]:
        if "copy" not in item:
            continue
        path = ROOT / item["copy"]
        if not path.is_file():
            found.append(f"missing copy: {item['copy']}")
        elif not item.get("copy_sha256"):
            found.append(f"missing copy checksum: {item['copy']}")
        elif reviewed.get(item["copy"]) != item["copy_sha256"]:
            found.append(f"reviewed checksum differs: {item['copy']}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != item["copy_sha256"]:
            found.append(f"changed copy: {item['copy']}")
    return found


def main():
    register = load()
    found = problems(register)
    if found:
        print("\n".join(found))
        return 1
    if "--check" in sys.argv:
        if (FOLDER / "README.md").read_text() != render(register):
            found.append("README.md is out of date")
        print("\n".join(found) or f"{len(register['documents'])} documents listed, all copies match")
        return 1 if found else 0
    (FOLDER / "README.md").write_text(render(register))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
