# xlsx-bi-toolkit — Claude Context

## Project Purpose

This is a **BI Reporting + Data Engineering toolkit** built on top of `xlsxwriter`. It provides a structured, config-driven pipeline for ingesting data from multiple sources, transforming it, validating quality, and generating professional-grade Excel reports.

The primary interface for Claude is the `/xlsx` skill (`.claude/commands/xlsx.md`), which enables AI-assisted report generation.

---

## Architecture Overview

```
xlsx-bi-toolkit/
├── .claude/
│   └── commands/
│       └── xlsx.md          ← /xlsx skill definition
│
├── src/
│   ├── pipeline/
│   │   ├── ingestion.py     ← DataIngester: CSV, JSON, Parquet, SQL, API
│   │   ├── transform.py     ← DataTransformer: ETL logic, KPI calculation
│   │   └── validation.py    ← DataValidator: schema checks, quality rules
│   │
│   ├── reports/
│   │   ├── builder.py       ← ReportBuilder base class (xlsxwriter wrapper)
│   │   ├── styles.py        ← Corporate style definitions
│   │   └── generators/
│   │       ├── sales.py     ← SalesReportGenerator
│   │       ├── finance.py   ← FinanceReportGenerator
│   │       └── operations.py← OperationsReportGenerator
│   │
│   ├── config/
│   │   └── settings.py      ← Configuration loader (YAML/env)
│   │
│   └── cli.py               ← CLI entry point
│
├── configs/
│   ├── sales_monthly.yaml   ← Example report config
│   └── schemas/             ← JSON schemas for config validation
│
├── data/
│   ├── raw/                 ← Input data (CSV, JSON, Parquet)
│   └── processed/           ← Transformed data cache
│
├── reports/
│   └── output/              ← Generated .xlsx files (gitignored)
│
├── tests/
│   ├── test_pipeline.py
│   ├── test_reports.py
│   └── fixtures/
│
└── pyproject.toml
```

---

## Key Design Decisions

### 1. Layered Pipeline
Data flows strictly through: **Ingest → Transform → Validate → Report**. Never skip layers. Validation failures produce warnings (non-critical) or raise exceptions (critical schema violations).

### 2. Config-Driven Reports
Reports are defined by YAML configs, not hardcoded logic. This allows business users to change report parameters without touching Python code.

### 3. xlsxwriter as the Core Engine
We use `xlsxwriter` directly (not openpyxl) for maximum control over formatting, charts, and performance on large datasets (100k+ rows). The `ReportBuilder` class wraps xlsxwriter with corporate style defaults.

### 4. Pandas + xlsxwriter Integration
Use `pd.DataFrame.to_excel()` only for raw data sheets. All formatted sheets are built manually via `ReportBuilder` for pixel-perfect output.

---

## Code Conventions

```python
# Always use type hints
def build_summary_sheet(self, df: pd.DataFrame, kpis: dict[str, float]) -> None:

# Use dataclasses for structured configs
@dataclass
class ReportConfig:
    title: str
    date_range: tuple[date, date]
    source: str
    kpis: list[str]

# Constants in UPPER_SNAKE_CASE, grouped in style modules
HEADER_FORMAT = {"bold": True, "bg_color": "#1F3864", "font_color": "#FFFFFF"}

# Generators are stateless — accept data, produce files
class SalesReportGenerator(ReportBuilder):
    def build(self, output_dir: Path) -> Path: ...
```

---

## Development Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Run all tests
pytest tests/ -v

# Generate sample report
python -m src.cli report --type sales --config configs/sales_monthly.yaml

# Lint + format
ruff check src/ && black src/

# Type checking
mypy src/
```

---

## Data Source Support Matrix

| Source     | Class Method              | Formats Supported      |
|------------|--------------------------|------------------------|
| CSV/TSV    | `ingester.from_csv()`    | `.csv`, `.tsv`         |
| JSON       | `ingester.from_json()`   | `.json`, `.jsonl`      |
| Parquet    | `ingester.from_parquet()`| `.parquet`, `.pq`      |
| SQL        | `ingester.from_sql()`    | PostgreSQL, MySQL, SQLite |
| REST API   | `ingester.from_api()`    | JSON response          |
| Excel      | `ingester.from_excel()`  | `.xlsx`, `.xls`        |

---

## Report Types Available

| Report Type  | Generator Class          | Description                          |
|-------------|--------------------------|--------------------------------------|
| `sales`     | `SalesReportGenerator`   | Revenue, pipeline, quota attainment  |
| `finance`   | `FinanceReportGenerator` | P&L, budget vs actual, cash flow     |
| `operations`| `OperationsReportGenerator`| SLA metrics, capacity, efficiency   |

---

## Environment Variables

```bash
DB_CONNECTION_STRING=postgresql://user:pass@host:5432/db
API_BASE_URL=https://api.internal.com/v2
REPORT_OUTPUT_DIR=reports/output
LOG_LEVEL=INFO
```

---

## Testing Philosophy

- **Unit tests**: Each pipeline layer tested in isolation with fixtures
- **Integration tests**: Full pipeline run on sample CSVs in `tests/fixtures/`
- **Snapshot tests**: Generated xlsx compared to reference files (byte-level diff of XML content)
- **No mocking xlsxwriter**: Test the actual output, not the mock

---

## When Claude Helps With This Project

- Use `/xlsx <description>` to generate a report from natural language
- Claude will suggest the appropriate generator, data transformations, and KPI definitions
- For new data sources, describe the schema and Claude will write the ingestion + transform code
- For custom report layouts, describe the business requirement and Claude will implement the `ReportBuilder` subclass
