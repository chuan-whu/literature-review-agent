"""Merge and deduplicate literature metadata JSON files (OpenAlex + Zotero + snowball).

Usage:
    uv run python deduplicate.py --inputs workspace/raw/openalex_raw.json workspace/raw/zotero_raw.json --out workspace/screened/deduped.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

STOPWORDS = {
    "a", "an", "the", "of", "in", "on", "for", "to", "and", "or", "with", "using",
    "based", "via", "from", "by", "as", "at", "into", "over", "under", "toward", "towards",
    "study", "analysis", "method", "approach", "novel", "new",
}


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip(), flags=re.I)
    return doi.lower()


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", title.lower())


def ascii_slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", text)
    return cleaned


def make_citekey(record: dict[str, Any], used: set[str]) -> str:
    authors = record.get("authors") or []
    if authors:
        first_author = authors[0].strip()
        # Handle "Last, First" or "First Last"
        if "," in first_author:
            surname = first_author.split(",", 1)[0].strip()
        else:
            surname = first_author.split()[-1].strip()
        surname = ascii_slug(surname) or "Anon"
    else:
        surname = "Anon"

    year = str(record.get("year") or "nd")

    title_words = re.findall(r"[A-Za-z0-9]+", record.get("title") or "")
    kw = ""
    for w in title_words:
        if w.lower() not in STOPWORDS and len(w) >= 3:
            kw = w.capitalize()
            break
    if not kw:
        kw = "Paper"

    base = f"{surname}{year}{kw}"
    key = base
    suffix = ord("a")
    while key in used:
        key = f"{base}{chr(suffix)}"
        suffix += 1
    used.add(key)
    return key


def merge_records(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing)

    # Merge sources list
    sources = set(existing.get("sources") or ([existing["source"]] if existing.get("source") else []))
    if incoming.get("source"):
        sources.add(incoming["source"])
    for s in incoming.get("sources") or []:
        sources.add(s)
    merged["sources"] = sorted(sources)

    # Prefer non-empty / richer fields
    for field in ("doi", "openalex_id", "zotero_key", "venue", "oa_url", "landing_url", "local_pdf"):
        if not merged.get(field) and incoming.get(field):
            merged[field] = incoming[field]

    if len(incoming.get("abstract") or "") > len(merged.get("abstract") or ""):
        merged["abstract"] = incoming["abstract"]
    if len(incoming.get("authors") or []) > len(merged.get("authors") or []):
        merged["authors"] = incoming["authors"]
    if (incoming.get("cited_by_count") or 0) > (merged.get("cited_by_count") or 0):
        merged["cited_by_count"] = incoming["cited_by_count"]
    if not merged.get("year") and incoming.get("year"):
        merged["year"] = incoming["year"]

    return merged


def deduplicate(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    by_doi: dict[str, int] = {}
    by_title: dict[str, int] = {}
    unique: list[dict[str, Any]] = []
    dup_count = 0

    for rec in records:
        doi = normalize_doi(rec.get("doi"))
        ntitle = normalize_title(rec.get("title"))
        if not ntitle:
            continue

        rec = dict(rec)
        rec["doi"] = doi
        if rec.get("source") and not rec.get("sources"):
            rec["sources"] = [rec["source"]]

        match_idx = None
        if doi and doi in by_doi:
            match_idx = by_doi[doi]
        elif ntitle in by_title:
            match_idx = by_title[ntitle]

        if match_idx is not None:
            unique[match_idx] = merge_records(unique[match_idx], rec)
            if doi:
                by_doi[doi] = match_idx
            by_title[ntitle] = match_idx
            dup_count += 1
        else:
            idx = len(unique)
            unique.append(rec)
            if doi:
                by_doi[doi] = idx
            by_title[ntitle] = idx

    # Sort by year desc, cited_by_count desc
    unique.sort(key=lambda r: (r.get("year") or 0, r.get("cited_by_count") or 0), reverse=True)

    used_keys: set[str] = set()
    for rec in unique:
        if not rec.get("citekey") or rec["citekey"] in used_keys:
            rec["citekey"] = make_citekey(rec, used_keys)
        else:
            used_keys.add(rec["citekey"])

    return unique, dup_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Deduplicate literature JSON files by DOI & title")
    parser.add_argument("--inputs", nargs="+", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    all_records: list[dict[str, Any]] = []
    for p in args.inputs:
        if not p.exists():
            print(f"WARN: Input not found, skipping: {p}")
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            all_records.extend(data)

    unique, dups = deduplicate(all_records)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(unique, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Input: {len(all_records)} | Duplicates removed: {dups} | Unique saved: {len(unique)} -> {args.out}")


if __name__ == "__main__":
    main()
