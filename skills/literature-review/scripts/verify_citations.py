"""Verify that every citation in report.md exists in references.bib and audit note provenance.

Usage:
    uv run python verify_citations.py --report workspace/deliverables/report.md --bib workspace/deliverables/references.bib --notes-dir workspace/notes
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def extract_bib_keys(bib_text: str) -> set[str]:
    return set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib_text))


def extract_report_citations(report_text: str) -> set[str]:
    keys: set[str] = set()
    # Match [@key] or [@key1; @key2]
    for block in re.findall(r"\[([^\]]*@[^\]]+)\]", report_text):
        for k in re.findall(r"@([A-Za-z0-9_:-]+)", block):
            keys.add(k)
    return keys


def audit_notes(notes_dir: Path | None) -> tuple[set[str], list[str]]:
    if not notes_dir or not notes_dir.exists():
        return set(), []
    note_keys: set[str] = set()
    abstract_only: list[str] = []
    for md in notes_dir.glob("*.md"):
        note_keys.add(md.stem)
        head = md.read_text(encoding="utf-8", errors="ignore")[:800]
        if "source_level: abstract_only" in head:
            abstract_only.append(md.stem)
    return note_keys, sorted(abstract_only)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify report.md citations against references.bib")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--bib", type=Path, required=True)
    parser.add_argument("--notes-dir", type=Path, default=None)
    args = parser.parse_args()

    report_text = args.report.read_text(encoding="utf-8")
    bib_text = args.bib.read_text(encoding="utf-8")

    bib_keys = extract_bib_keys(bib_text)
    cited_keys = extract_report_citations(report_text)
    note_keys, abstract_only = audit_notes(args.notes_dir)

    missing_in_bib = sorted(cited_keys - bib_keys)
    unused_in_report = sorted(bib_keys - cited_keys)
    missing_notes = sorted(cited_keys - note_keys) if note_keys else []

    print(f"BibTeX entries      : {len(bib_keys)}")
    print(f"Unique cited keys   : {len(cited_keys)}")
    print(f"Missing in BibTeX   : {len(missing_in_bib)}")
    if missing_in_bib:
        print("  ERROR - Undefined citations:", ", ".join(missing_in_bib))
    if unused_in_report:
        print(f"Uncited BibTeX keys : {len(unused_in_report)} ({', '.join(unused_in_report[:10])})")
    if missing_notes:
        print(f"Cited without note  : {len(missing_notes)} ({', '.join(missing_notes[:10])})")
    if abstract_only:
        print(f"Abstract-only notes : {len(abstract_only)} ({', '.join(abstract_only)})")

    if missing_in_bib or len(cited_keys) == 0:
        sys.exit(1)
    print("PASS: All citations in report.md are verified against references.bib.")


if __name__ == "__main__":
    main()
