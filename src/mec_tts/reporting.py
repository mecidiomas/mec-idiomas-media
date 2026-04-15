# Geração de nome/caminho de relatório e escrita do Excel de saída
#
# Features:
# - OUTPUT: freeze header, autofilter, autosize, row color by Status
# - HasError (bool) and StatusIcon (int) helper columns
# - Highlight rows when ErrorMessage is not empty
# - IconSetRule in StatusIcon column (Excel native icons)
# - ERRORS sheet (filtered HasError==True)
# - SUMMARY sheet (counts per Status) + bar chart

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import FormulaRule, IconSetRule
from openpyxl.styles import Alignment, Font, PatternFill

from .settings import CONFIG


def next_run_number(report_dir: Path, date_str: str, prefix: str) -> int:
    """Return next run number for a given date/prefix based on existing files."""
    pattern = f"{prefix}_{date_str}_run"
    existing = list(report_dir.glob(f"{pattern}*.xlsx"))

    max_n = 0
    for p in existing:
        name = p.stem
        if "_run" not in name:
            continue
        try:
            nn = int(name.split("_run")[-1])
            max_n = max(max_n, nn)
        except ValueError:
            # Ignore files that don't match pattern exactly
            pass

    return max_n + 1


def build_report_path() -> Path:
    """Build a report path with date + incremental run number."""
    date_str = datetime.now().strftime(CONFIG.report_date_format)
    run_n = next_run_number(CONFIG.out_reports_dir, date_str, CONFIG.report_prefix)
    return CONFIG.out_reports_dir / f"{CONFIG.report_prefix}_{date_str}_run{run_n:02d}.xlsx"


def _autosize_columns(ws, df: pd.DataFrame, min_w: int = 10, max_w: int = 60, sample_n: int = 200) -> None:
    """Simple autosize using header + a sample of rows (to keep it fast)."""
    for idx, col_name in enumerate(df.columns, start=1):
        series = df[col_name].astype(str).fillna("")
        sample = series.head(sample_n).tolist()
        max_len = max([len(str(col_name))] + [len(v) for v in sample]) if sample else len(str(col_name))
        width = max(min_w, min(max_w, max_len + 2))
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width


def _style_header(ws, n_cols: int) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E79")  # dark blue
    header_font = Font(bold=True, color="FFFFFF")
    header_alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)

    for c in range(1, n_cols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

    ws.row_dimensions[1].height = 22


def _apply_status_row_colors(
    ws,
    status_col_letter: str,
    first_data_row: int,
    last_row: int,
    last_col_letter: str,
) -> None:
    """Color full rows according to Status value."""

    def add_rule(status_value: str, hex_color: str) -> None:
        fill = PatternFill("solid", fgColor=hex_color)
        # Use first_data_row as base; Excel applies formula per-row automatically.
        formula = f'${status_col_letter}{first_data_row}="{status_value}"'
        rule = FormulaRule(formula=[formula], fill=fill)
        ws.conditional_formatting.add(f"A{first_data_row}:{last_col_letter}{last_row}", rule)

    add_rule("ERROR", "FFC7CE")    # light red
    add_rule("SUCCESS", "C6EFCE")  # light green
    add_rule("SKIPPED", "E7E6E6")  # light gray
    add_rule("DRY_RUN", "DDEBF7")  # light blue


def _apply_error_message_highlight(
    ws,
    err_col_letter: str,
    first_data_row: int,
    last_row: int,
    last_col_letter: str,
) -> None:
    """Highlight full rows if ErrorMessage is non-empty (even if Status != ERROR)."""
    fill = PatternFill("solid", fgColor="FFF2CC")  # light yellow (attention)
    formula = f"LEN(TRIM(${err_col_letter}{first_data_row}))>0"
    rule = FormulaRule(formula=[formula], fill=fill)
    ws.conditional_formatting.add(f"A{first_data_row}:{last_col_letter}{last_row}", rule)


def _apply_status_icons(ws, icon_col_letter: str, first_data_row: int, last_row: int) -> None:
    """
    Add Excel native icon set to StatusIcon column.
    We expect StatusIcon numeric values: 0 (OK), 1 (Warn), 2 (Error).
    """
    rng = f"{icon_col_letter}{first_data_row}:{icon_col_letter}{last_row}"
    rule = IconSetRule(
        icon_style="3Symbols",  # usually green check / yellow exclamation / red cross (varies by Excel)
        type="num",
        values=[0, 1, 2],
        showValue=False,
        percent=None,
        reverse=False,
    )
    ws.conditional_formatting.add(rng, rule)


def _insert_helper_columns(df_out: pd.DataFrame) -> pd.DataFrame:
    """
    Add helper columns:
      - HasError: boolean (Status == ERROR OR ErrorMessage filled)
      - StatusIcon: int mapping for IconSetRule (0 ok, 1 warn, 2 error)
    Reorder columns to start with: StatusIcon, Status, HasError, ...
    """
    df = df_out.copy()

    status = df.get("Status", pd.Series([""] * len(df), index=df.index)).fillna("").astype(str)
    err_msg = df.get("ErrorMessage", pd.Series([""] * len(df), index=df.index)).fillna("").astype(str)

    has_error = status.eq("ERROR") | err_msg.str.strip().ne("")
    df["HasError"] = has_error

    def _icon_code(s: str) -> int:
        if s == "ERROR":
            return 2
        if s == "SUCCESS":
            return 0
        if s in {"SKIPPED", "DRY_RUN"}:
            return 1
        return 1

    df["StatusIcon"] = status.map(_icon_code).astype(int)

    cols = list(df.columns)
    preferred = [c for c in ["StatusIcon", "Status", "HasError"] if c in cols]
    remaining = [c for c in cols if c not in preferred]
    return df[preferred + remaining]


def _add_summary_chart(ws) -> None:
    """
    Add a bar chart to SUMMARY sheet.
    Expected:
      A1: Status, B1: Count
      A2..: statuses, B2..: counts
    """
    max_row = ws.max_row
    if max_row < 2:
        return

    chart = BarChart()
    chart.title = "Distribuição de Status da Geração de Áudios"
    chart.style = 10
    chart.y_axis.title = "Quantidade"
    chart.x_axis.title = "Status"
    chart.type = "col"

    data = Reference(ws, min_col=2, min_row=1, max_row=max_row)      # Count
    cats = Reference(ws, min_col=1, min_row=2, max_row=max_row)      # Status labels
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)

    chart.height = 10
    chart.width = 18

    # Place to the right of the summary table
    ws.add_chart(chart, "D2")


def write_report(report_path: Path, df_out: pd.DataFrame) -> None:
    """Write the report XLSX with formatting, helper columns, and summary chart."""
    report_path.parent.mkdir(parents=True, exist_ok=True)

    # Add helper columns to OUTPUT
    df_out2 = _insert_helper_columns(df_out)

    # ERRORS sheet includes anything flagged by HasError
    if "HasError" in df_out2.columns:
        df_errors = df_out2[df_out2["HasError"].eq(True)]
    else:
        df_errors = (
            df_out2[df_out2.get("Status", pd.Series(dtype=str)).eq("ERROR")]
            if "Status" in df_out2.columns
            else df_out2.iloc[0:0]
        )

    # SUMMARY sheet: counts per status
    if "Status" in df_out2.columns:
        df_summary = (
            df_out2["Status"]
            .fillna("")
            .astype(str)
            .value_counts(dropna=False)
            .rename_axis("Status")
            .reset_index(name="Count")
        )
    else:
        df_summary = pd.DataFrame([{"Status": "N/A", "Count": len(df_out2)}])

    with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
        # Write sheets
        df_out2.to_excel(writer, sheet_name="OUTPUT", index=False)
        df_errors.to_excel(writer, sheet_name="ERRORS", index=False)
        df_summary.to_excel(writer, sheet_name="SUMMARY", index=False)

        wb = writer.book

        # =========================
        # OUTPUT styles
        # =========================
        ws = wb["OUTPUT"]
        n_rows = ws.max_row
        n_cols = ws.max_column

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        _style_header(ws, n_cols)
        _autosize_columns(ws, df_out2)

        if n_rows >= 2:
            last_col_letter = ws.cell(row=1, column=n_cols).column_letter

            # Row colors by Status
            if "Status" in df_out2.columns:
                status_idx = list(df_out2.columns).index("Status") + 1
                status_col_letter = ws.cell(row=1, column=status_idx).column_letter
                _apply_status_row_colors(
                    ws,
                    status_col_letter=status_col_letter,
                    first_data_row=2,
                    last_row=n_rows,
                    last_col_letter=last_col_letter,
                )

            # Highlight when ErrorMessage not empty
            if "ErrorMessage" in df_out2.columns:
                err_idx = list(df_out2.columns).index("ErrorMessage") + 1
                err_col_letter = ws.cell(row=1, column=err_idx).column_letter
                _apply_error_message_highlight(
                    ws,
                    err_col_letter=err_col_letter,
                    first_data_row=2,
                    last_row=n_rows,
                    last_col_letter=last_col_letter,
                )

            # Icons in StatusIcon column
            if "StatusIcon" in df_out2.columns:
                icon_idx = list(df_out2.columns).index("StatusIcon") + 1
                icon_col_letter = ws.cell(row=1, column=icon_idx).column_letter
                _apply_status_icons(ws, icon_col_letter=icon_col_letter, first_data_row=2, last_row=n_rows)

                # Make icon column narrow and centered
                ws.column_dimensions[icon_col_letter].width = 5
                for r in range(2, n_rows + 1):
                    ws[f"{icon_col_letter}{r}"].alignment = Alignment(horizontal="center", vertical="center")

        # =========================
        # ERRORS styles
        # =========================
        ws_err = wb["ERRORS"]
        ws_err.freeze_panes = "A2"
        ws_err.auto_filter.ref = ws_err.dimensions
        _style_header(ws_err, ws_err.max_column)
        _autosize_columns(ws_err, df_errors if not df_errors.empty else df_out2.head(0))

        # =========================
        # SUMMARY styles + chart
        # =========================
        ws_sum = wb["SUMMARY"]
        ws_sum.freeze_panes = "A2"
        ws_sum.auto_filter.ref = ws_sum.dimensions
        _style_header(ws_sum, ws_sum.max_column)
        _autosize_columns(ws_sum, df_summary)
        _add_summary_chart(ws_sum)
