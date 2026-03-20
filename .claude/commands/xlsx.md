# /xlsx — BI Report Generator Skill

You are acting as a **Senior BI Developer + Data Engineer**. When this command is invoked, your job is to generate a professional Excel report using the `xlsxwriter`-powered reporting engine in this project.

---

## Workflow

1. **Understand the request**: What data, KPIs, dimensions, and time ranges does the user want?
2. **Locate or generate data**: Use `src/pipeline/ingestion.py` for data loading, `src/pipeline/transform.py` for transformations.
3. **Select or design a report template**: Check `src/reports/generators/` for existing generators. If none fits, build a new one extending `ReportBuilder`.
4. **Generate the `.xlsx`** using `xlsxwriter` via `src/reports/builder.py`.
5. **Save output** to `reports/output/` with a timestamped filename.
6. **Report back** to the user with:
   - Path to the generated file
   - Summary of sheets, charts, and KPIs included
   - Any data quality warnings from the validation layer

---

## Report Design Standards

### Structure
- **Sheet 1 — Executive Summary**: KPI scorecards, trend sparklines, top-level charts
- **Sheet 2+ — Detail Views**: Dimension breakdowns, full data tables, drill-downs
- **Sheet Last — Data**: Raw processed data (hidden by default, password-protected optional)

### Formatting Rules
```python
# Color palette (corporate-safe)
COLORS = {
    "header_bg":     "#1F3864",   # dark navy
    "header_fg":     "#FFFFFF",
    "accent":        "#2E75B6",   # brand blue
    "positive":      "#70AD47",   # green
    "negative":      "#FF0000",   # red
    "neutral":       "#FFB900",   # amber
    "row_alt":       "#DCE6F1",   # light blue alternating rows
    "total_bg":      "#F2F2F2",
}

# Typography
FONTS = {
    "header": {"bold": True, "font_size": 11, "font_name": "Calibri"},
    "title":  {"bold": True, "font_size": 14, "font_name": "Calibri"},
    "body":   {"font_size": 10, "font_name": "Calibri"},
    "kpi":    {"bold": True, "font_size": 20, "font_name": "Calibri"},
}
```

### Mandatory Elements
- **Freeze panes** on all data sheets (row 1 + column A minimum)
- **Auto-filter** on all tabular data
- **Column widths** auto-sized with a 2-char padding
- **Print area** defined for all printable sheets
- **Conditional formatting** for KPI columns (traffic light: red/amber/green)
- **Named ranges** for all chart source data
- **Sheet protection** on summary sheets (allow filtering/sorting only)

---

## Chart Guidelines

| Chart Type       | Use Case                                    |
|-----------------|---------------------------------------------|
| `column`        | Period comparisons, budget vs actual        |
| `line`          | Trends over time, moving averages           |
| `bar`           | Rankings, horizontal comparisons            |
| `pie`/`doughnut`| Share/composition (max 6 segments)          |
| `scatter`       | Correlation analysis                        |
| `area`          | Cumulative metrics, stacked composition     |

Always set:
- Chart title with the metric name and time range
- Axis labels with units
- Legend positioned at the bottom
- Gridlines: major only, light gray (#D9D9D9)
- No chart borders

---

## Code Pattern to Follow

```python
from src.pipeline.ingestion import DataIngester
from src.pipeline.transform import DataTransformer
from src.pipeline.validation import DataValidator
from src.reports.generators.sales import SalesReportGenerator

# 1. Ingest
ingester = DataIngester(source="csv", path="data/raw/sales.csv")
df = ingester.load()

# 2. Transform
transformer = DataTransformer(df)
df = transformer.add_period_columns().calculate_kpis().run()

# 3. Validate
validator = DataValidator(df)
report_metadata = validator.run()  # raises on critical failures

# 4. Generate report
generator = SalesReportGenerator(df, metadata=report_metadata)
output_path = generator.build(output_dir="reports/output/")

print(f"Report ready: {output_path}")
```

---

## CLI Usage

```bash
# Generate a specific report
python -m src.cli report --type sales --from 2024-01-01 --to 2024-12-31

# Generate from a config file
python -m src.cli report --config configs/monthly_kpis.yaml

# Validate data only
python -m src.cli validate --source data/raw/sales.csv

# List available report templates
python -m src.cli list-reports
```

---

## When Building a NEW Report Generator

1. Create `src/reports/generators/<name>.py`
2. Extend `ReportBuilder` from `src/reports/builder.py`
3. Implement:
   - `build_summary_sheet()` — executive view
   - `build_detail_sheet()` — granular data
   - `build_charts()` — all visualizations
4. Register in `src/reports/__init__.py`
5. Add a config schema in `configs/schemas/<name>.yaml`

---

## Output Naming Convention

```
reports/output/{report_type}_{YYYY-MM-DD}_{HH-MM}.xlsx
# Example:
reports/output/sales_executive_2024-12-31_09-30.xlsx
```

---

## $ARGUMENTS

The user invoked `/xlsx` with the following arguments: **$ARGUMENTS**

Parse the arguments to determine:
- Report type (sales, finance, operations, custom)
- Date range or period
- Data source (path or named source in config)
- Output format preferences
- Any specific KPIs or dimensions to include

If arguments are missing or ambiguous, ask the user for clarification before proceeding.
