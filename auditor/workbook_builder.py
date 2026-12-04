"""Styled multi-sheet Excel workbook generator using openpyxl."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from auditor.pipeline import AuditSummary

HEADER_FILL = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="1B365D")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="1B365D")

STATUS_FILLS = {
    "OK": PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid"),
    "WARNING": PatternFill(start_color="FFF8E1", end_color="FFF8E1", fill_type="solid"),
    "ERROR": PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid"),
}

THIN_BORDER = Border(
    left=Side(style="thin", color="D0D7DE"),
    right=Side(style="thin", color="D0D7DE"),
    top=Side(style="thin", color="D0D7DE"),
    bottom=Side(style="thin", color="D0D7DE"),
)

PLN_FORMAT = '#,##0.00 "zł"'


def _auto_fit_columns(ws) -> None:
    for col_idx in range(1, ws.max_column + 1):
        max_len = 0
        col_letter = get_column_letter(col_idx)
        for row_idx in range(1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 48)


def build_audit_workbook(
    df: pd.DataFrame,
    summary: AuditSummary,
    output_path: str | Path,
) -> Path:
    """Create a styled two-sheet Excel audit workbook from audited invoice records."""
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # Sheet 1: Summary & KPIs
    ws_summary = wb.active
    ws_summary.title = "Summary & KPIs"
    ws_summary["A1"] = "InvoiceFlowAuditor — ERP Data Quality Report"
    ws_summary["A1"].font = TITLE_FONT

    ws_summary["A3"] = "Audit Metrics"
    ws_summary["A3"].font = SECTION_FONT

    kpi_rows = [
        ("Total Records Processed", summary.total_rows, None),
        ("Verified OK", summary.ok_rows, None),
        ("Warnings (VAT / Metadata)", summary.warning_rows, None),
        ("Errors (NIP / Date / Duplicates)", summary.error_rows, None),
        ("Duplicate Invoices Detected", summary.duplicate_count, None),
        ("Valid Net Volume", summary.total_net_pln, PLN_FORMAT),
        ("Valid Gross Volume", summary.total_gross_pln, PLN_FORMAT),
    ]

    for idx, (label, value, num_fmt) in enumerate(kpi_rows, start=4):
        cell_label = ws_summary.cell(row=idx, column=1, value=label)
        cell_val = ws_summary.cell(row=idx, column=2, value=value)
        cell_label.font = Font(name="Calibri", size=11, bold=True)
        cell_label.border = THIN_BORDER
        cell_val.border = THIN_BORDER
        cell_val.alignment = Alignment(horizontal="right")
        if num_fmt:
            cell_val.number_format = num_fmt

    ws_summary["A12"] = "Top Contractors (Valid Net Volume)"
    ws_summary["A12"].font = SECTION_FONT
    ws_summary.cell(row=13, column=1, value="Contractor").fill = HEADER_FILL
    ws_summary.cell(row=13, column=1).font = HEADER_FONT
    ws_summary.cell(row=13, column=2, value="Net Total (PLN)").fill = HEADER_FILL
    ws_summary.cell(row=13, column=2).font = HEADER_FONT

    for offset, (contractor, amount) in enumerate(summary.top_contractors, start=14):
        c_name = ws_summary.cell(row=offset, column=1, value=contractor)
        c_amt = ws_summary.cell(row=offset, column=2, value=amount)
        c_name.border = THIN_BORDER
        c_amt.border = THIN_BORDER
        c_amt.number_format = PLN_FORMAT

    _auto_fit_columns(ws_summary)

    # Sheet 2: Invoice Audit Log
    ws_log = wb.create_sheet(title="Invoice Audit Log")
    ws_log.freeze_panes = "A2"

    headers = [
        "Invoice Number",
        "Issue Date",
        "Contractor Name",
        "NIP",
        "Net Amount",
        "VAT %",
        "Gross Amount",
        "Audit Status",
        "Audit Notes",
    ]
    for col_idx, header in enumerate(headers, start=1):
        cell = ws_log.cell(row=1, column=col_idx, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    columns_order = [
        "invoice_number",
        "issue_date",
        "contractor_name",
        "contractor_nip",
        "net_amount",
        "vat_rate",
        "gross_amount",
        "audit_status",
        "audit_notes",
    ]

    for row_idx, (_, record) in enumerate(df.iterrows(), start=2):
        status = str(record["audit_status"])
        row_fill = STATUS_FILLS.get(status)
        for col_idx, col_key in enumerate(columns_order, start=1):
            cell = ws_log.cell(row=row_idx, column=col_idx, value=record[col_key])
            cell.border = THIN_BORDER
            if row_fill is not None:
                cell.fill = row_fill
            if col_key in {"net_amount", "gross_amount"}:
                cell.number_format = PLN_FORMAT
                cell.alignment = Alignment(horizontal="right")
            elif col_key == "vat_rate":
                cell.number_format = "0.0"
                cell.alignment = Alignment(horizontal="right")
            elif col_key == "audit_status":
                cell.font = Font(name="Calibri", size=11, bold=True)
                cell.alignment = Alignment(horizontal="center")

    _auto_fit_columns(ws_log)
    wb.save(destination)
    return destination
