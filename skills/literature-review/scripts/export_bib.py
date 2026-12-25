"""Generate clean, hallucination-free BibTeX (references.bib) from verified metadata JSON.

Usage:
    uv run python export_bib.py --input workspace/screened/screened.json --out workspace/deliverables/references.bib --only-included
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def bib_escape(val: str) -> str:
    val = re.sub(r"\s+", " ", (val or "").strip())
    return val.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")


def format_authors(authors: list[str]) -> str:
    cleaned = [re.sub(r"\s+", " ", a.strip()) for a in (authors or []) if a and a.strip()]
    return " and ".join(cleaned) if cleaned else "Anonymous"


def entry_type(raw_type: str | None) -> str:
    t = (raw_type or "").lower()
    if "proceedings" in t or "conference" in t:
        return "inproceedings"
    if "book" in t or "chapter" in t:
        return "incollection"
    if "preprint" in t:
        return "misc"
    return "article"


def record_to_bibtex(rec: dict[str, Any]) -> str:
    etype = entry_type(rec.get("type"))
    key = rec.get("citekey") or "unknown"
    title = bib_escape(rec.get("title") or "")
    authors = format_authors(rec.get("authors") or [])
    year = str(rec.get("year") or "")
    venue = bib_escape(rec.get("venue") or "")
    doi = (rec.get("doi") or "").strip()
    url = (rec.get("landing_url") or rec.get("oa_url") or "").strip()

    fields = [
        ("author", authors),
        ("title", f"{{{title}}}"),
        ("year", year),
    ]
    if venue:
        venue_field = "booktitle" if etype in ("inproceedings", "incollection") else "journal"
        fields.append((venue_field, venue))
    if doi:
        fields.append(("doi", doi))
    if url:
        fields.append(("url", url))

    lines = [f"@{etype}{{{key},"]
    for idx, (fname, fval) in enumerate(fields):
        if not fval:
            continue
        comma = "," if idx < len(fields) - 1 else ""
        lines.append(f"  {fname} = {{{fval}}}{comma}")
    lines.append("}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export verified literature JSON to BibTeX")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only-included", action="store_true", help="Only export records with decision=='include'")
    args = parser.parse_args()

    records = json.loads(args.input.read_text(encoding="utf-8"))
    if args.only_included:
        records = [r for r in records if r.get("decision") == "include"]

    entries = [record_to_bibtex(r) for r in records]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n\n".join(entries) + ("\n" if entries else ""), encoding="utf-8")
    print(f"Exported {len(entries)} BibTeX entries to {args.out}")


if __name__ == "__main__":
    main()
