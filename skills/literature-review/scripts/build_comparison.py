"""Build a formatted, publication-grade literature comparison matrix (.xlsx).

Usage:
    uv run python build_comparison.py --input workspace/screened/comparison_data.json --output workspace/deliverables/comparison.xlsx
"""

from __future__ import annotations

import argparse
import json
from collections import OrderedDict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROUTE_FILLS = [
    "EAF2F8",
    "E8F8F5",
    "FEF9E7",
    "F5EEF8",
    "FDEDEC",
    "EAFAF1",
]


def build_workbook(data: dict, output_path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "文献对比矩阵"

    columns: list[str] = data.get("columns") or []
    rows: list[dict] = data.get("rows") or []
    if not columns and rows:
        columns = list(rows[0].keys())

    thin_side = Side(style="thin", color="D0D7DE")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(name="Microsoft YaHei", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10, color="1F2328")
    bold_font = Font(name="Microsoft YaHei", size=10, bold=True, color="1F2328")

    # Write header
    ws.append(columns)
    ws.row_dimensions[1].height = 28
    for col_idx in range(1, len(columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    # Map route name -> soft pastel fill color
    route_col_name = "技术路线" if "技术路线" in columns else None
    route_color_map: dict[str, PatternFill] = OrderedDict()

    for r_idx, row in enumerate(rows, start=2):
        values = [row.get(c, "") for c in columns]
        ws.append(values)

        route_val = str(row.get(route_col_name, "")).strip() if route_col_name else ""
        if route_val and route_val not in route_color_map:
            hex_c = ROUTE_FILLS[len(route_color_map) % len(ROUTE_FILLS)]
            route_color_map[route_val] = PatternFill(start_color=hex_c, end_color=hex_c, fill_type="solid")

        row_fill = route_color_map.get(route_val)
        max_lines = 1
        for c_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.font = bold_font if c_idx == 1 else body_font
            if row_fill:
                cell.fill = row_fill
            is_short = c_idx <= 2
            cell.alignment = Alignment(
                horizontal="center" if is_short else "left",
                vertical="top",
                wrap_text=True,
            )
            cell.border = border
            text_len = len(str(val or ""))
            max_lines = max(max_lines, (text_len // 22) + 1)

        ws.row_dimensions[r_idx].height = max(24, min(95, max_lines * 16))

    # Set column widths
    for c_idx, col_name in enumerate(columns, start=1):
        col_letter = get_column_letter(c_idx)
        if col_name in ("年份", "来源深度"):
            width = 11
        elif col_name in ("CiteKey", "技术路线"):
            width = 20
        elif any(k in col_name for k in ("优势", "局限", "核心", "方法", "问题", "度量", "数据集")):
            width = 30
        else:
            width = 22
        ws.column_dimensions[col_letter].width = width

    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(max(1, len(columns)))}{max(1, len(rows) + 1)}"

    # Second sheet: Route summary with live Excel formulas
    ws2 = wb.create_sheet(title="技术路线汇总")
    ws2.append(["技术路线", "论文数量", "占比"])
    ws2.row_dimensions[1].height = 26
    for c_idx in range(1, 4):
        cell = ws2.cell(row=1, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    last_data_row = max(2, len(rows) + 1)
    if route_col_name:
        route_col_letter = get_column_letter(columns.index(route_col_name) + 1)
        routes = list(route_color_map.keys())
        total_row = len(routes) + 2
        for i, rname in enumerate(routes, start=2):
            ws2.cell(row=i, column=1, value=rname)
            ws2.cell(
                row=i,
                column=2,
                value=f"=COUNTIF('文献对比矩阵'!${route_col_letter}$2:${route_col_letter}${last_data_row}, A{i})",
            )
            ws2.cell(row=i, column=3, value=f"=IF($B${total_row}>0, B{i}/$B${total_row}, 0)")
            for c_idx in range(1, 4):
                cell = ws2.cell(row=i, column=c_idx)
                cell.font = body_font
                cell.border = border
                if c_idx == 1:
                    cell.fill = route_color_map[rname]
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif c_idx == 2:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.number_format = "0.0%"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
            ws2.row_dimensions[i].height = 22

        ws2.cell(row=total_row, column=1, value="合计")
        ws2.cell(row=total_row, column=2, value=f"=SUM(B2:B{total_row - 1})" if routes else 0)
        ws2.cell(row=total_row, column=3, value=f"=SUM(C2:C{total_row - 1})" if routes else 0)
        for c_idx in range(1, 4):
            cell = ws2.cell(row=total_row, column=c_idx)
            cell.font = bold_font
            cell.border = border
            cell.alignment = Alignment(horizontal="center" if c_idx > 1 else "left", vertical="center")
            if c_idx == 3:
                cell.number_format = "0.0%"

    ws2.column_dimensions["A"].width = 28
    ws2.column_dimensions["B"].width = 14
    ws2.column_dimensions["C"].width = 14

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    print(f"Built comparison matrix ({len(rows)} rows, {len(columns)} cols) -> {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build formatted comparison.xlsx from JSON")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    build_workbook(data, args.output)


if __name__ == "__main__":
    main()
