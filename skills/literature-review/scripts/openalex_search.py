"""OpenAlex REST API search, citation snowballing, and local Zotero read-only export.

Usage:
    uv run python openalex_search.py search --query "origin destination flow clustering" --from-year 2021 --limit 80 --out workspace/raw/openalex_raw.json
    uv run python openalex_search.py snowball --seed-ids W12345,W67890 --out workspace/raw/snowball_raw.json
    uv run python openalex_search.py zotero --query "flow clustering" --out workspace/raw/zotero_raw.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

import requests

OPENALEX_BASE = "https://api.openalex.org"
HEADERS = {"User-Agent": "literature-review-agent/0.1 (mailto:research@example.org)"}


def reconstruct_abstract(inv_index: dict[str, list[int]] | None) -> str:
    if not inv_index:
        return ""
    max_pos = max((max(pos) for pos in inv_index.values() if pos), default=-1)
    if max_pos < 0:
        return ""
    words = [""] * (max_pos + 1)
    for word, positions in inv_index.items():
        for p in positions:
            if 0 <= p <= max_pos:
                words[p] = word
    return " ".join(w for w in words if w).strip()


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    doi = doi.strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
    return doi.lower()


def parse_openalex_work(work: dict[str, Any]) -> dict[str, Any]:
    authors = []
    for auth in work.get("authorships") or []:
        name = (auth.get("author") or {}).get("display_name")
        if name:
            authors.append(name)

    primary = work.get("primary_location") or {}
    source_obj = primary.get("source") or {}
    venue = source_obj.get("display_name") or ""

    oa_info = work.get("open_access") or {}
    oa_url = primary.get("pdf_url") or oa_info.get("oa_url") or ""

    # Check best_oa_location for direct PDF URL
    best_oa = work.get("best_oa_location") or {}
    if best_oa.get("pdf_url"):
        oa_url = best_oa["pdf_url"]

    openalex_id = (work.get("id") or "").rsplit("/", 1)[-1]
    return {
        "source": "openalex",
        "openalex_id": openalex_id,
        "doi": normalize_doi(work.get("doi")),
        "title": (work.get("display_name") or work.get("title") or "").strip(),
        "year": work.get("publication_year"),
        "authors": authors,
        "venue": venue,
        "type": work.get("type") or "article",
        "cited_by_count": work.get("cited_by_count") or 0,
        "abstract": reconstruct_abstract(work.get("abstract_inverted_index")),
        "oa_url": oa_url,
        "landing_url": primary.get("landing_page_url") or work.get("doi") or "",
        "referenced_works": [w.rsplit("/", 1)[-1] for w in (work.get("referenced_works") or [])[:50]],
        "cited_by_api_url": work.get("cited_by_api_url") or "",
    }


def get_with_retry(url: str, params: dict[str, Any] | None = None, max_retries: int = 3) -> requests.Response:
    for attempt in range(max_retries):
        resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
        if resp.status_code != 429:
            return resp
        retry_after = 5
        try:
            retry_after = int(resp.json().get("retryAfter", retry_after))
        except Exception:
            pass
        wait_s = min(max(retry_after, 2), 45)
        if attempt < max_retries - 1:
            print(f"OpenAlex rate-limited (429); retrying in {wait_s}s... (Tip: set OPENALEX_API_KEY for uninterrupted access)")
            time.sleep(wait_s)
    return resp


def search_openalex(
    query: str,
    from_year: int | None,
    to_year: int | None,
    limit: int,
    sort: str,
    email: str | None = None,
    api_key: str | None = None,
) -> list[dict[str, Any]]:
    filters = ["type:article|preprint|book-chapter|review"]
    if from_year:
        filters.append(f"from_publication_date:{from_year}-01-01")
    if to_year:
        filters.append(f"to_publication_date:{to_year}-12-31")

    results: list[dict[str, Any]] = []
    per_page = min(100, limit)
    cursor = "*"

    while len(results) < limit:
        params: dict[str, Any] = {
            "search": query,
            "filter": ",".join(filters),
            "sort": sort,
            "per-page": per_page,
            "cursor": cursor,
        }
        if email:
            params["mailto"] = email
        if api_key:
            params["api_key"] = api_key

        resp = get_with_retry(f"{OPENALEX_BASE}/works", params=params)
        resp.raise_for_status()
        payload = resp.json()
        works = payload.get("results") or []
        if not works:
            break
        for w in works:
            results.append(parse_openalex_work(w))
            if len(results) >= limit:
                break
        next_cursor = (payload.get("meta") or {}).get("next_cursor")
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
        time.sleep(0.15)

    return results


def snowball_openalex(seed_ids: list[str], max_per_seed: int = 20) -> list[dict[str, Any]]:
    collected: dict[str, dict[str, Any]] = {}

    for raw_id in seed_ids:
        wid = raw_id.strip().rsplit("/", 1)[-1]
        if not wid:
            continue

        # 1. Seed details (for backward references)
        r = requests.get(f"{OPENALEX_BASE}/works/{wid}", headers=HEADERS, timeout=30)
        if r.status_code != 200:
            continue
        seed = r.json()
        ref_ids = [w.rsplit("/", 1)[-1] for w in (seed.get("referenced_works") or [])[:max_per_seed]]

        # Batch fetch backward references
        if ref_ids:
            filter_str = "openalex:" + "|".join(ref_ids[:40])
            br = requests.get(
                f"{OPENALEX_BASE}/works",
                params={"filter": filter_str, "per-page": min(50, max_per_seed)},
                headers=HEADERS,
                timeout=30,
            )
            if br.status_code == 200:
                for w in br.json().get("results") or []:
                    parsed = parse_openalex_work(w)
                    parsed["snowball_relation"] = f"backward_of:{wid}"
                    collected[parsed["openalex_id"]] = parsed

        # 2. Forward citations (sorted by citation count desc)
        fr = requests.get(
            f"{OPENALEX_BASE}/works",
            params={
                "filter": f"cites:{wid}",
                "sort": "cited_by_count:desc",
                "per-page": min(50, max_per_seed),
            },
            headers=HEADERS,
            timeout=30,
        )
        if fr.status_code == 200:
            for w in fr.json().get("results") or []:
                parsed = parse_openalex_work(w)
                parsed["snowball_relation"] = f"forward_of:{wid}"
                collected[parsed["openalex_id"]] = parsed

        time.sleep(0.2)

    return list(collected.values())


def query_local_zotero(zotero_dir: Path, query: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    sqlite_path = zotero_dir / "zotero.sqlite"
    if not sqlite_path.exists():
        raise FileNotFoundError(f"Zotero database not found at {sqlite_path}")

    # Copy to temp file so we never lock a running Zotero instance
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = Path(tmpdir) / "zotero_copy.sqlite"
        shutil.copy2(sqlite_path, tmp_db)
        con = sqlite3.connect(str(tmp_db))
        cur = con.cursor()

        # Fetch basic metadata for regular items (exclude attachments/notes)
        rows = cur.execute(
            """
            SELECT i.itemID, i.key, it.typeName,
                   MAX(CASE WHEN f.fieldName = 'title' THEN idv.value END) AS title,
                   MAX(CASE WHEN f.fieldName = 'date' THEN idv.value END) AS date,
                   MAX(CASE WHEN f.fieldName = 'DOI' THEN idv.value END) AS doi,
                   MAX(CASE WHEN f.fieldName = 'publicationTitle' THEN idv.value END) AS venue,
                   MAX(CASE WHEN f.fieldName = 'abstractNote' THEN idv.value END) AS abstract,
                   MAX(CASE WHEN f.fieldName = 'url' THEN idv.value END) AS url
            FROM items i
            JOIN itemTypes it ON i.itemTypeID = it.itemTypeID
            LEFT JOIN itemData id ON i.itemID = id.itemID
            LEFT JOIN fields f ON id.fieldID = f.fieldID
            LEFT JOIN itemDataValues idv ON id.valueID = idv.valueID
            WHERE it.typeName NOT IN ('attachment', 'note', 'annotation')
              AND i.itemID NOT IN (SELECT itemID FROM deletedItems)
            GROUP BY i.itemID
            """
        ).fetchall()

        # Creators map
        creators_map: dict[int, list[str]] = {}
        for item_id, first_name, last_name in cur.execute(
            """
            SELECT ic.itemID, c.firstName, c.lastName
            FROM itemCreators ic
            JOIN creators c ON ic.creatorID = c.creatorID
            ORDER BY ic.itemID, ic.orderIndex
            """
        ).fetchall():
            name = " ".join(p for p in [first_name, last_name] if p).strip()
            if name:
                creators_map.setdefault(item_id, []).append(name)

        # PDF attachment map
        pdf_map: dict[int, str] = {}
        storage_dir = zotero_dir / "storage"
        for parent_id, att_key, path_val in cur.execute(
            """
            SELECT ia.parentItemID, i.key, ia.path
            FROM itemAttachments ia
            JOIN items i ON ia.itemID = i.itemID
            WHERE ia.contentType = 'application/pdf'
              AND ia.parentItemID IS NOT NULL
            """
        ).fetchall():
            if not path_val:
                continue
            if path_val.startswith("storage:"):
                fname = path_val.split("storage:", 1)[1]
                candidate = storage_dir / att_key / fname
                if candidate.exists():
                    pdf_map[parent_id] = str(candidate)
            elif Path(path_val).exists():
                pdf_map[parent_id] = path_val

        con.close()

    keywords = [k.lower() for k in re.split(r"\s+", (query or "").strip()) if k]
    records: list[dict[str, Any]] = []
    for item_id, key, type_name, title, date_val, doi, venue, abstract, url in rows:
        if not title:
            continue
        blob = f"{title} {abstract or ''} {venue or ''}".lower()
        if keywords and not all(k in blob for k in keywords):
            continue
        year_match = re.search(r"(19|20)\d{2}", date_val or "")
        year = int(year_match.group(0)) if year_match else None
        records.append(
            {
                "source": "zotero",
                "zotero_key": key,
                "doi": normalize_doi(doi),
                "title": title.strip(),
                "year": year,
                "authors": creators_map.get(item_id, []),
                "venue": (venue or "").strip(),
                "type": type_name,
                "cited_by_count": 0,
                "abstract": (abstract or "").strip(),
                "oa_url": "",
                "landing_url": (url or "").strip(),
                "local_pdf": pdf_map.get(item_id, ""),
            }
        )
        if len(records) >= limit:
            break

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenAlex search / snowball & local Zotero export")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search", help="Search OpenAlex works")
    p_search.add_argument("--query", required=True)
    p_search.add_argument("--from-year", type=int, default=None)
    p_search.add_argument("--to-year", type=int, default=None)
    p_search.add_argument("--limit", type=int, default=80)
    p_search.add_argument("--sort", default="relevance_score:desc")
    p_search.add_argument("--email", default=os.environ.get("OPENALEX_EMAIL"))
    p_search.add_argument("--api-key", default=os.environ.get("OPENALEX_API_KEY"))
    p_search.add_argument("--out", type=Path, required=True)

    p_snow = sub.add_parser("snowball", help="Backward & forward citation snowballing")
    p_snow.add_argument("--seed-ids", required=True, help="Comma-separated OpenAlex work IDs (e.g. W123,W456)")
    p_snow.add_argument("--max-per-seed", type=int, default=20)
    p_snow.add_argument("--out", type=Path, required=True)

    p_zot = sub.add_parser("zotero", help="Export matching items from local Zotero SQLite (read-only)")
    p_zot.add_argument("--zotero-dir", type=Path, default=Path.home() / "Zotero")
    p_zot.add_argument("--query", default="", help="Space-separated keywords (empty = export all)")
    p_zot.add_argument("--limit", type=int, default=200)
    p_zot.add_argument("--out", type=Path, required=True)

    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    if args.cmd == "search":
        data = search_openalex(args.query, args.from_year, args.to_year, args.limit, args.sort, args.email, args.api_key)
    elif args.cmd == "snowball":
        seeds = [s for s in args.seed_ids.split(",") if s.strip()]
        data = snowball_openalex(seeds, args.max_per_seed)
    else:
        data = query_local_zotero(args.zotero_dir, args.query, args.limit)

    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(data)} records to {args.out}")


if __name__ == "__main__":
    main()
