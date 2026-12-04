"""Validation and normalization rules for Polish ERP invoice exports."""

from __future__ import annotations

import re
from datetime import datetime

NIP_WEIGHTS = (6, 5, 7, 2, 3, 4, 5, 6, 7)
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y")


def verify_polish_nip(raw_nip: object) -> tuple[bool, str]:
    """Normalize and validate a 10-digit Polish NIP using modulo-11 checksum."""
    if raw_nip is None:
        return False, ""

    cleaned = re.sub(r"[\s\-]", "", str(raw_nip).strip().upper())
    if cleaned.startswith("PL"):
        cleaned = cleaned[2:]

    if len(cleaned) != 10 or not cleaned.isdigit():
        return False, cleaned

    digits = [int(ch) for ch in cleaned]
    checksum = sum(weight * digit for weight, digit in zip(NIP_WEIGHTS, digits[:9])) % 11
    if checksum == 10:
        return False, cleaned

    return checksum == digits[9], cleaned


def normalize_invoice_date(raw_date: object) -> str | None:
    """Parse common ERP date strings into ISO-8601 YYYY-MM-DD format."""
    if raw_date is None:
        return None

    text = str(raw_date).strip()
    if not text or text.lower() == "nan":
        return None

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_amount(raw_value: object) -> float | None:
    """Convert localized numeric strings (e.g. '1 250,50 zł') into float."""
    if raw_value is None:
        return None

    text = str(raw_value).strip()
    if not text or text.lower() == "nan":
        return None

    text = re.sub(r"(?i)(pln|zł|zl)", "", text)
    text = text.replace("\u00a0", "").replace(" ", "")

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        return round(float(text), 2)
    except ValueError:
        return None


def check_gross_calculation(
    net_amount: float | None,
    vat_rate: float | None,
    gross_amount: float | None,
    tolerance: float = 0.02,
) -> bool:
    """Verify that net * (1 + vat_rate / 100) matches gross within tolerance."""
    if net_amount is None or vat_rate is None or gross_amount is None:
        return False
    expected_gross = round(net_amount * (1.0 + vat_rate / 100.0), 2)
    return abs(expected_gross - gross_amount) <= tolerance
