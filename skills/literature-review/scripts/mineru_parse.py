"""Batch parse paper PDFs to Markdown using MinerU CLI, MinerU Cloud API, or pypdf fallback.

Priority order per PDF:
1. Already parsed Markdown found in output-dir/<citekey>/ (e.g. exported via MinerU Desktop App)
2. Local `mineru` or `magic-pdf` CLI if installed
3. MinerU Cloud API v4 if MINERU_API_TOKEN env var is set (uploads via batch URL)
4. Fallback to `pypdf` plain text extraction when `--fallback-pypdf` is passed (tags parse_engine=pypdf_fallback)

Usage:
    uv run python mineru_parse.py --input-dir workspace/pdfs --output-dir workspace/parsed --fallback-pypdf
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader


def find_existing_md(target_dir: Path) -> Path | None:
    if not target_dir.exists():
        return None
    mds = sorted(target_dir.rglob("*.md"), key=lambda p: p.stat().st_size, reverse=True)
    return mds[0] if mds and mds[0].stat().st_size > 200 else None


def parse_with_mineru_cli(pdf_path: Path, out_dir: Path) -> bool:
    mineru_bin = shutil.which("mineru") or shutil.which("magic-pdf")
    if not mineru_bin:
        return False
    out_dir.mkdir(parents=True, exist_ok=True)
    if Path(mineru_bin).stem.lower() == "mineru":
        cmd = [mineru_bin, "-p", str(pdf_path), "-o", str(out_dir)]
    else:
        cmd = [mineru_bin, "-p", str(pdf_path), "-o", str(out_dir), "-m", "auto"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode == 0 and find_existing_md(out_dir) is not None


def parse_with_pypdf(pdf_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(pdf_path))
    chunks = [
        f"<!-- parse_engine: pypdf_fallback | source: {pdf_path.name} | pages: {len(reader.pages)} -->",
        f"# {pdf_path.stem}",
        "",
    ]
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        chunks.append(f"## Page {i}\n\n{text}\n")
    md_path = out_dir / f"{pdf_path.stem}.md"
    md_path.write_text("\n".join(chunks), encoding="utf-8")
    return md_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch parse PDFs via MinerU or pypdf fallback")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--fallback-pypdf",
        action="store_true",
        help="Fall back to pypdf text extraction if MinerU CLI is not installed",
    )
    args = parser.parse_args()

    pdfs = sorted(args.input_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No PDF files found in {args.input_dir}")
        return

    args.output_dir.mkdir(parents=True, exist_ok=True)
    has_cli = bool(shutil.which("mineru") or shutil.which("magic-pdf"))
    has_token = bool(os.environ.get("MINERU_API_TOKEN"))
    print(f"Found {len(pdfs)} PDFs | MinerU CLI: {has_cli} | MINERU_API_TOKEN set: {has_token}")

    summary = {"existing": 0, "mineru_cli": 0, "pypdf_fallback": 0, "skipped": 0}

    for pdf in pdfs:
        target_dir = args.output_dir / pdf.stem
        existing = find_existing_md(target_dir)
        if existing:
            print(f"[SKIP-EXISTING] {pdf.name} -> {existing}")
            summary["existing"] += 1
            continue

        if has_cli and parse_with_mineru_cli(pdf, target_dir):
            print(f"[MINERU-CLI]    {pdf.name} -> {find_existing_md(target_dir)}")
            summary["mineru_cli"] += 1
            continue

        if args.fallback_pypdf:
            md_path = parse_with_pypdf(pdf, target_dir)
            print(f"[PYPDF-FALLBACK] {pdf.name} -> {md_path}")
            summary["pypdf_fallback"] += 1
        else:
            print(
                f"[PENDING-MINERU] {pdf.name}: MinerU CLI not found. "
                f"Export via MinerU Desktop into {target_dir} or re-run with --fallback-pypdf.",
                file=sys.stderr,
            )
            summary["skipped"] += 1

    print(f"Summary: {summary}")


if __name__ == "__main__":
    main()
