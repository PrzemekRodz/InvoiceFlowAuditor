"""Core data ingestion and auditing pipeline for ERP invoice exports."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from auditor.rules import (
    check_gross_calculation,
    normalize_invoice_date,
    parse_amount,
    verify_polish_nip,
)

REQUIRED_COLUMNS = (
    "invoice_number",
    "issue_date",
    "contractor_name",
    "contractor_nip",
    "net_amount",
    "vat_rate",
    "gross_amount",
)


@dataclass(frozen=True)
class AuditSummary:
    """Aggregated quality and financial metrics produced by the pipeline."""

    total_rows: int
    ok_rows: int
    warning_rows: int
    error_rows: int
    duplicate_count: int
    total_net_pln: float
    total_gross_pln: float
    top_contractors: list[tuple[str, float]]


def _read_csv_flexible(path: Path) -> pd.DataFrame:
    encodings = ("utf-8-sig", "utf-8", "cp1250")
    last_error: Exception | None = None
    for enc in encodings:
        try:
            sample = path.read_text(encoding=enc)[:2048]
            dialect = csv.Sniffer().sniff(sample, delimiters=",;")
            return pd.read_csv(path, dtype=str, encoding=enc, sep=dialect.delimiter, keep_default_na=False)
        except Exception as exc:
            last_error = exc
            try:
                return pd.read_csv(path, dtype=str, encoding=enc, keep_default_na=False)
            except Exception as inner_exc:
                last_error = inner_exc
    raise ValueError(f"Failed to read CSV file '{path}': {last_error}")


def load_raw_dataset(input_path: str | Path) -> pd.DataFrame:
    """Load raw ERP export from CSV or Excel with standardized column names."""
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input dataset not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = _read_csv_flexible(path)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(path, dtype=str, keep_default_na=False)
    else:
        raise ValueError(f"Unsupported input format '{suffix}'. Use .csv or .xlsx.")

    df.columns = [str(col).strip().lower() for col in df.columns]
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    return df


def run_audit_pipeline(input_path: str | Path) -> tuple[pd.DataFrame, AuditSummary]:
    """Validate, normalize, and score all invoice rows in an ERP export."""
    raw_df = load_raw_dataset(input_path).copy()
    seen_invoices: set[str] = set()
    audited_rows: list[dict[str, object]] = []

    duplicate_count = 0

    for _, row in raw_df.iterrows():
        invoice_num = str(row["invoice_number"]).strip()
        contractor = " ".join(str(row["contractor_name"]).split())
        iso_date = normalize_invoice_date(row["issue_date"])
        nip_valid, nip_norm = verify_polish_nip(row["contractor_nip"])

        net_val = parse_amount(row["net_amount"])
        vat_val = parse_amount(row["vat_rate"])
        gross_val = parse_amount(row["gross_amount"])
        vat_ok = check_gross_calculation(net_val, vat_val, gross_val)

        errors: list[str] = []
        warnings: list[str] = []

        if not invoice_num:
            errors.append("Missing invoice number")
        elif invoice_num in seen_invoices:
            errors.append("Duplicate invoice number")
            duplicate_count += 1
        else:
            seen_invoices.add(invoice_num)

        if iso_date is None:
            errors.append("Invalid issue date")

        if not contractor:
            warnings.append("Missing contractor name")

        if not nip_valid:
            errors.append("Invalid Polish NIP checksum")

        if net_val is None or vat_val is None or gross_val is None:
            errors.append("Non-numeric monetary or VAT field")
        elif not vat_ok:
            warnings.append("Gross amount differs from Net + VAT")

        if errors:
            status = "ERROR"
        elif warnings:
            status = "WARNING"
        else:
            status = "OK"

        notes = "; ".join(errors + warnings) if (errors or warnings) else "Verified"

        audited_rows.append(
            {
                "invoice_number": invoice_num,
                "issue_date": iso_date or str(row["issue_date"]).strip(),
                "contractor_name": contractor,
                "contractor_nip": nip_norm or str(row["contractor_nip"]).strip(),
                "net_amount": net_val if net_val is not None else 0.0,
                "vat_rate": vat_val if vat_val is not None else 0.0,
                "gross_amount": gross_val if gross_val is not None else 0.0,
                "audit_status": status,
                "audit_notes": notes,
            }
        )

    audited_df = pd.DataFrame(audited_rows)
    non_dup_ok_df = audited_df[audited_df["audit_status"] != "ERROR"]
    total_net = round(float(non_dup_ok_df["net_amount"].sum()), 2) if not non_dup_ok_df.empty else 0.0
    total_gross = round(float(non_dup_ok_df["gross_amount"].sum()), 2) if not non_dup_ok_df.empty else 0.0

    top_series = (
        non_dup_ok_df.groupby("contractor_name")["net_amount"]
        .sum()
        .sort_values(ascending=False)
        .head(5)
    )
    top_contractors = [(str(name), round(float(val), 2)) for name, val in top_series.items()]

    summary = AuditSummary(
        total_rows=len(audited_df),
        ok_rows=int((audited_df["audit_status"] == "OK").sum()),
        warning_rows=int((audited_df["audit_status"] == "WARNING").sum()),
        error_rows=int((audited_df["audit_status"] == "ERROR").sum()),
        duplicate_count=duplicate_count,
        total_net_pln=total_net,
        total_gross_pln=total_gross,
        top_contractors=top_contractors,
    )
    return audited_df, summary
