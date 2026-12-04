# InvoiceFlowAuditor

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Data_Pipeline-150458?style=flat-square&logo=pandas&logoColor=white)
![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel_Reporting-217346?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

**InvoiceFlowAuditor** is an automated **ERP sales & invoice data quality pipeline** that validates raw accounting exports (CSV/Excel), catches compliance and arithmetic anomalies, and builds management-ready Excel audit workbooks. Designed for **Data Analysts**, **ERP System Assistants**, and **Python Automation Engineers**.

---

## Key Capabilities

- **Polish Tax ID (NIP) Verification (`rules.py`)**
  - Normalizes formatting (`PL` prefixes, hyphens, spaces) and validates the 10-digit **Ministry of Finance modulo-11 checksum**.
- **Date & Amount Normalization (`rules.py`)**
  - Standardizes mixed ERP date formats (`YYYY-MM-DD`, `DD.MM.YYYY`, `DD/MM/YYYY`) into ISO-8601 (`YYYY-MM-DD`).
  - Parses European/Polish numeric formats (spaces as thousand separators, comma decimals, currency suffixes) and verifies `Net * (1 + VAT%) == Gross` within rounding tolerance (`±0.02 PLN`).
- **Automated Audit Pipeline (`pipeline.py`)**
  - Detects duplicate invoice numbers, invalid NIPs, malformed dates, and VAT mismatches, assigning clear `OK` / `WARNING` / `ERROR` audit statuses and aggregated KPIs.
- **Styled Excel Reporting (`workbook_builder.py`)**
  - Generates a two-sheet `openpyxl` workbook:
    1. **`Summary & KPIs`** — executive metrics, anomaly counts, net/gross totals, and top contractors.
    2. **`Invoice Audit Log`** — color-coded audit rows, frozen headers, Polish PLN currency formatting, and auto-adjusted column widths.

---

## Project Structure

```text
InvoiceFlowAuditor/
├── main.py                           # CLI entry point and logging configuration
├── requirements.txt                  # Dependencies (pandas, openpyxl, pytest)
├── auditor/
│   ├── __init__.py                   # Package metadata
│   ├── rules.py                      # NIP checksum, date, amount, and VAT rules
│   ├── pipeline.py                   # Data ingestion, deduplication, and KPI aggregation
│   └── workbook_builder.py           # Styled multi-sheet Excel generator
├── sample_data/
│   └── sales_export_sample.csv       # Sample ERP export with realistic edge cases
└── tests/
    └── test_rules_and_pipeline.py    # Unit and integration tests (pytest)
```

---

## Installation

```bash
git clone https://github.com/CBDxSitz/InvoiceFlowAuditor.git
cd InvoiceFlowAuditor
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

---

## Usage Examples

```bash
# Run pipeline on included sample ERP dataset
python main.py

# Audit a custom CSV or Excel export and specify output workbook path
python main.py --input path/to/erp_export.csv --output audit_2026_10.xlsx

# Fail with non-zero exit code when ERROR rows are detected (useful in CI/batch jobs)
python main.py --input sample_data/sales_export_sample.csv --strict --verbose
```

---

## Running Tests

```bash
pytest -v
```

---

## Author

**Przemysław Rodziewicz** — [GitHub](https://github.com/CBDxSitz)  
Licensed under the [MIT License](LICENSE).
