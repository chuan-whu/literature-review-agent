"""Collect PDFs for included papers from local Zotero attachments or OA/arXiv URLs.

Outputs missing PDFs to a markdown checklist so the researcher can manually add paywalled PDFs.

Usage:
    uv run python fetch_oa_pdf.py --input workspace/screened/screened.json --pdf-dir workspace/pdfs --missing-out workspace/screened/missing_pdfs.md
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path
from typing import Any

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; literature-review-agent/0.1)"}


def candidate_pdf_urls(rec: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    for key in ("oa_url", "landing_url"):
        u = (rec.get(key) or "").strip()
        if not u:
            continue
        # Convert arXiv abstract URL to direct PDF URL
        m = re.match(r"https?://arxiv\.org/abs/([^\s?#]+)", u, flags=re.I)
        if m:
            urls.append(f"https://arxiv.org/pdf/{m.group(1)}.pdf")
        else:
            urls.append(u)
    return urls


def is_pdf_bytes(chunk: bytes) -> bool:
    return chunk.startswith(b"%PDF-")


def try_download_pdf(url: str, dest: Path, timeout: int = 25) -> bool:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, stream=True, allow_redirects=True)
        if resp.status_code != 200:
            return False
        it = resp.iter_content(chunk_size=8192)
        first = next(it, b"")
        if not is_pdf_bytes(first):
            return False
        with dest.open("wb") as f:
            f.write(first)
            for chunk in it:
                if chunk:
                    f.write(chunk)
        return dest.stat().st_size > 1024
    except Exception:
        if dest.exists():
            dest.unlink(missing_ok=True)
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch local/OA PDFs for included papers")
    parser.add_argument("--input", type=Path, required=True, help="screened.json or deduped.json")
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--missing-out", type=Path, required=True)
    parser.add_argument("--only-included", action="store_true", help="Only fetch items with decision=='include'")
    args = parser.parse_args()

    records = json.loads(args.input.read_text(encoding="utf-8"))
    args.pdf_dir.mkdir(parents=True, exist_ok=True)
    args.missing_out.parent.mkdir(parents=True, exist_ok=True)

    obtained: list[str] = []
    missing: list[dict[str, Any]] = []

    for rec in records:
        if args.only_included and rec.get("decision") != "include":
            continue
        citekey = rec.get("citekey") or "unknown"
        dest = args.pdf_dir / f"{citekey}.pdf"

        if dest.exists() and dest.stat().st_size > 1024:
            obtained.append(f"{citekey} (already exists)")
            continue

        # 1. Local Zotero PDF attachment
        local_pdf = rec.get("local_pdf")
        if local_pdf and Path(local_pdf).exists():
            shutil.copy2(local_pdf, dest)
            obtained.append(f"{citekey} (from Zotero)")
            continue

        # 2. OA / arXiv direct download
        ok = False
        for url in candidate_pdf_urls(rec):
            if try_download_pdf(url, dest):
                obtained.append(f"{citekey} (downloaded OA)")
                ok = True
                break

        if not ok:
            missing.append(rec)

    lines = [
        "# 待补充全文 PDF 清单",
        "",
        f"- 已获取全文：**{len(obtained)}** 篇（存放在 `{args.pdf_dir}`）",
        f"- 缺失全文（受付费墙或反爬限制）：**{len(missing)}** 篇",
        "",
        "如需精读以下论文，请手动下载 PDF 并按 `CiteKey.pdf` 命名放入上述目录；或确认仅基于摘要记录。",
        "",
        "| CiteKey | 年份 | 标题 | DOI / 链接 |",
        "| --- | --- | --- | --- |",
    ]
    for rec in missing:
        doi = rec.get("doi") or ""
        link = f"https://doi.org/{doi}" if doi else (rec.get("landing_url") or "")
        title = (rec.get("title") or "").replace("|", "\\|")
        lines.append(f"| `{rec.get('citekey')}` | {rec.get('year') or ''} | {title} | {link} |")

    args.missing_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"PDFs ready: {len(obtained)} | Missing: {len(missing)} -> {args.missing_out}")


if __name__ == "__main__":
    main()
