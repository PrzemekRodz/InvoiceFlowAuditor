"""Unit and integration tests for InvoiceFlowAuditor."""

from __future__ import annotations

from pathlib import Path

import pytest

from auditor.pipeline import run_audit_pipeline
from auditor.rules import (
    check_gross_calculation,
    normalize_invoice_date,
    parse_amount,
    verify_polish_nip,
)
from auditor.workbook_builder import build_audit_workbook


@pytest.mark.parametrize(
    "raw_nip,expected_valid,expected_norm",
    [
        ("526-025-09-95", True, "5260250995"),
        ("PL7740001454", True, "7740001454"),
        ("677 006 54 06", True, "6770065406"),
        ("9542751368", True, "9542751368"),
        ("1234567890", False, "1234567890"),
        ("12345", False, "12345"),
        ("", False, ""),
    ],
)
def test_verify_polish_nip(raw_nip: str, expected_valid: bool, expected_norm: str) -> None:
    is_valid, normalized = verify_polish_nip(raw_nip)
    assert is_valid is expected_valid
    assert normalized == expected_norm


@pytest.mark.parametrize(
    "raw_date,expected_iso",
    [
        ("2026-10-02", "2026-10-02"),
        ("05.10.2026", "2026-10-05"),
        ("12/10/2026", "2026-10-12"),
        ("invalid-date", None),
        ("", None),
    ],
)
def test_normalize_invoice_date(raw_date: str, expected_iso: str | None) -> None:
    assert normalize_invoice_date(raw_date) == expected_iso


def test_parse_amount_and_vat_math() -> None:
    assert parse_amount("2 460,00 zł") == 2460.00
    assert parse_amount("1234.56") == 1234.56
    assert check_gross_calculation(1000.0, 23.0, 1230.0) is True
    assert check_gross_calculation(1000.0, 23.0, 1250.0) is False


def test_pipeline_and_workbook_generation(tmp_path: Path) -> None:
    csv_path = tmp_path / "invoices.csv"
    csv_path.write_text(
        "invoice_number,issue_date,contractor_name,contractor_nip,net_amount,vat_rate,gross_amount\n"
        "FV/1,2026-10-01,Alpha Sp. z o.o.,5260250995,1000.00,23,1230.00\n"
        "FV/1,2026-10-01,Alpha Sp. z o.o.,5260250995,1000.00,23,1230.00\n"
        "FV/2,02.10.2026,Beta S.A.,7740001454,500.00,23,620.00\n"
        "FV/3,2026-10-03,Gamma Ltd,1234567890,200.00,23,246.00\n",
        encoding="utf-8",
    )

    audited_df, summary = run_audit_pipeline(csv_path)
    assert summary.total_rows == 4
    assert summary.ok_rows == 1
    assert summary.warning_rows == 1
    assert summary.error_rows == 2
    assert summary.duplicate_count == 1
    assert summary.total_net_pln == 1500.00

    xlsx_path = build_audit_workbook(audited_df, summary, tmp_path / "out.xlsx")
    assert xlsx_path.exists()
    assert xlsx_path.stat().st_size > 0
