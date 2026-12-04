"""CLI entry point for InvoiceFlowAuditor."""

from __future__ import annotations

import argparse
import logging
import sys

from auditor.pipeline import run_audit_pipeline
from auditor.workbook_builder import build_audit_workbook


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """Build command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="invoice-auditor",
        description="Validate ERP sales invoice exports and generate styled Excel audit reports.",
    )
    parser.add_argument(
        "--input",
        default="sample_data/sales_export_sample.csv",
        help="Path to raw CSV or XLSX ERP export (default: sample_data/sales_export_sample.csv).",
    )
    parser.add_argument(
        "--output",
        default="invoice_audit_report.xlsx",
        help="Destination path for styled Excel workbook (default: invoice_audit_report.xlsx).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any ERROR rows are detected.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed debug logging.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute ERP invoice validation and Excel report generation."""
    _configure_utf8_streams()
    args = build_parser().parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    logger = logging.getLogger("invoice_auditor")

    try:
        audited_df, summary = run_audit_pipeline(args.input)
        output_file = build_audit_workbook(audited_df, summary, args.output)
    except Exception as exc:
        logger.error("Audit pipeline failed: %s", exc)
        return 2

    logger.info(
        "Processed %d rows | OK: %d | WARNING: %d | ERROR: %d | Duplicates: %d",
        summary.total_rows,
        summary.ok_rows,
        summary.warning_rows,
        summary.error_rows,
        summary.duplicate_count,
    )
    logger.info("Audit workbook written to: %s", output_file)

    if args.strict and summary.error_rows > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
