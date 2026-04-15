# MEC Idiomas – Images
# Relatórios (Excel) com formatação e destaque visual, inspirado no módulo mec_tts.

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import FormulaRule, IconSetRule
from openpyxl.styles import Alignment, Font, PatternFill

from .settings import CONFIG


# ---------------------------------------------------------------------------
# Utilitários de nome/caminho do relatório
# ---------------------------------------------------------------------------

def next_run_number(report_dir: Path, date_str: str, prefix: str) -> int:
    """Retorna o próximo número sequencial de execução (run) para o dia."""
    pattern = f"{prefix}_{date_str}_run"
    existing = list(report_dir.glob(f"{pattern}*.xlsx"))

    max_n = 0
    for p in existing:
        name = p.stem
        if "_run" in name:
            try:
                nn = int(name.split("_run")[-1])
                max_n = max(max_n, nn)
            except ValueError:
                pass

    return max_n + 1


def build_report_path() -> Path:
    """Gera o caminho de relatório no padrão: <prefix>_<YYYY-MM-DD>_runXX.xlsx"""
    date_str = datetime.now().strftime(CONFIG.report_date_format)
    run_n = next_run_number(CONFIG.out_reports_dir, date_str, CONFIG.report_prefix)
    return CONFIG.out_reports_dir / f"{CONFIG.report_prefix}_{date_str}_run{run_n:02d}.xlsx"


# ---------------------------------------------------------------------------
# Estilos e formatação
# ---------------------------------------------------------------------------

def _autosize_columns(ws, df: pd.DataFrame, min_w: int = 10, max_w: int = 70) -> None:
    """Ajuste simples de largura baseado no maior conteúdo por coluna (com amostra)."""
    for idx, col_name in enumerate(df.columns, start=1):
        series = df[col_name].astype(str).fillna("")
        sample = series.head(300).tolist()
        max_len = max([len(str(col_name))] + [len(v) for v in sample]) if sample else len(str(col_name))
        width = max(min_w, min(max_w, max_len + 2))
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width


def _style_header(ws, n_cols: int) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E79")  # azul escuro
    header_font = Font(bold=True, color="FFFFFF")
    header_alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)

    for c in range(1, n_cols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

    ws.row_dimensions[1].height = 24


def _apply_status_row_colors(ws, status_col_letter: str, first_data_row: int, last_row: int, last_col_letter: str) -> None:
    """Coloração da linha inteira a partir do valor de Status."""

    def add_rule(status_value: str, hex_color: str):
        fill = PatternFill("solid", fgColor=hex_color)
        formula = f'${status_col_letter}{first_data_row}="{status_value}"'
        rule = FormulaRule(formula=[formula], fill=fill)
        ws.conditional_formatting.add(f"A{first_data_row}:{last_col_letter}{last_row}", rule)

    # Estados mais comuns do pipeline de imagens
    add_rule("ERROR", "FFC7CE")     # vermelho claro
    add_rule("SUCCESS", "C6EFCE")   # verde claro
    add_rule("SKIPPED", "E7E6E6")   # cinza claro
    add_rule("DRY_RUN", "DDEBF7")   # azul claro
    add_rule("TODO", "FFF2CC")      # amarelo claro (pendência)


def _apply_error_message_highlight(ws, err_col_letter: str, first_data_row: int, last_row: int, last_col_letter: str) -> None:
    """Destaque (linha inteira) quando ErrorMessage não está vazio."""
    fill = PatternFill("solid", fgColor="FFF2CC")  # amarelo claro
    formula = f"LEN(TRIM(${err_col_letter}{first_data_row}))>0"
    rule = FormulaRule(formula=[formula], fill=fill)
    ws.conditional_formatting.add(f"A{first_data_row}:{last_col_letter}{last_row}", rule)


def _apply_status_icons(ws, icon_col_letter: str, first_data_row: int, last_row: int) -> None:
    """Aplica IconSetRule sobre a coluna numérica StatusIcon (0/1/2)."""
    rng = f"{icon_col_letter}{first_data_row}:{icon_col_letter}{last_row}"
    rule = IconSetRule(
        icon_style="3Symbols",
        type="num",
        values=[0, 1, 2],
        showValue=False,
        percent=None,
        reverse=False,
    )
    ws.conditional_formatting.add(rng, rule)


def _insert_helper_columns(df_out: pd.DataFrame) -> pd.DataFrame:
    """
    Adiciona colunas utilitárias:
      - HasError: True se Status == ERROR ou ErrorMessage preenchido
      - StatusIcon: 0 (OK), 1 (atenção), 2 (erro)

    Reordena para: StatusIcon, Status, HasError, ...
    """
    df = df_out.copy()

    status = df.get("Status", pd.Series([""] * len(df), index=df.index)).fillna("").astype(str)
    err_msg = df.get("ErrorMessage", pd.Series([""] * len(df), index=df.index)).fillna("").astype(str)

    df["HasError"] = status.eq("ERROR") | err_msg.str.strip().ne("")

    def _icon_code(s: str) -> int:
        if s == "ERROR":
            return 2
        if s == "SUCCESS":
            return 0
        # TODO / SKIPPED / DRY_RUN / outros -> atenção
        return 1

    df["StatusIcon"] = status.map(_icon_code).astype(int)

    cols = list(df.columns)
    preferred = [c for c in ["StatusIcon", "Status", "HasError"] if c in cols]
    remaining = [c for c in cols if c not in preferred]
    return df[preferred + remaining]


def _add_summary_chart(ws_sum) -> None:
    """Insere gráfico (BarChart) na aba SUMMARY a partir do range Status/Count."""
    # Espera colunas: A=Status, B=Count (com header na linha 1)
    max_row = ws_sum.max_row
    if max_row < 2:
        return

    data = Reference(ws_sum, min_col=2, min_row=1, max_col=2, max_row=max_row)
    cats = Reference(ws_sum, min_col=1, min_row=2, max_row=max_row)

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Resumo por Status"
    chart.y_axis.title = "Quantidade"
    chart.x_axis.title = "Status"

    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)

    # rótulos com valores
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showVal = True

    ws_sum.add_chart(chart, "D2")


# ---------------------------------------------------------------------------
# Escrita do relatório
# ---------------------------------------------------------------------------

def write_report(report_path: Path, df_out: pd.DataFrame) -> None:
    """Escreve relatório Excel com abas OUTPUT, ERRORS e SUMMARY."""
    report_path.parent.mkdir(parents=True, exist_ok=True)

    df_out2 = _insert_helper_columns(df_out)

    # ERRORS: inclui qualquer linha com HasError=True
    if "HasError" in df_out2.columns:
        df_errors = df_out2[df_out2["HasError"].eq(True)]
    else:
        df_errors = df_out2[df_out2.get("Status", pd.Series(dtype=str)).eq("ERROR")] if "Status" in df_out2.columns else df_out2.iloc[0:0]

    df_summary = (
        df_out2["Status"].value_counts(dropna=False).rename_axis("Status").reset_index(name="Count")
        if "Status" in df_out2.columns
        else pd.DataFrame([{ "Status": "N/A", "Count": len(df_out2) }])
    )

    with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
        df_out2.to_excel(writer, sheet_name="OUTPUT", index=False)
        df_errors.to_excel(writer, sheet_name="ERRORS", index=False)
        df_summary.to_excel(writer, sheet_name="SUMMARY", index=False)

        wb = writer.book

        # -------------------------
        # OUTPUT
        # -------------------------
        ws = wb["OUTPUT"]
        n_rows = ws.max_row
        n_cols = ws.max_column

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

        _style_header(ws, n_cols)
        _autosize_columns(ws, df_out2)

        if n_rows >= 2:
            last_col_letter = ws.cell(row=1, column=n_cols).column_letter

            # Ícones (StatusIcon)
            if "StatusIcon" in df_out2.columns:
                icon_idx = list(df_out2.columns).index("StatusIcon") + 1
                icon_col_letter = ws.cell(row=1, column=icon_idx).column_letter
                _apply_status_icons(ws, icon_col_letter, first_data_row=2, last_row=n_rows)

            # Coloração por Status
            if "Status" in df_out2.columns:
                status_idx = list(df_out2.columns).index("Status") + 1
                status_col_letter = ws.cell(row=1, column=status_idx).column_letter
                _apply_status_row_colors(ws, status_col_letter, first_data_row=2, last_row=n_rows, last_col_letter=last_col_letter)

            # Destaque por ErrorMessage não vazio
            if "ErrorMessage" in df_out2.columns:
                err_idx = list(df_out2.columns).index("ErrorMessage") + 1
                err_col_letter = ws.cell(row=1, column=err_idx).column_letter
                _apply_error_message_highlight(ws, err_col_letter, first_data_row=2, last_row=n_rows, last_col_letter=last_col_letter)

        # -------------------------
        # ERRORS
        # -------------------------
        ws_err = wb["ERRORS"]
        ws_err.freeze_panes = "A2"
        ws_err.auto_filter.ref = ws_err.dimensions
        _style_header(ws_err, ws_err.max_column)
        _autosize_columns(ws_err, df_errors if not df_errors.empty else df_out2.head(0))

        # -------------------------
        # SUMMARY
        # -------------------------
        ws_sum = wb["SUMMARY"]
        ws_sum.freeze_panes = "A2"
        ws_sum.auto_filter.ref = ws_sum.dimensions
        _style_header(ws_sum, ws_sum.max_column)
        _autosize_columns(ws_sum, df_summary)

        _add_summary_chart(ws_sum)
