"""
Demo script — generates all sample reports in one shot.

Run:
    python demo.py

Requires:
    pip install xlsxwriter pandas
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("demo")


def run_sales_report() -> Path:
    from src.pipeline.ingestion import DataIngester
    from src.pipeline.transform import DataTransformer
    from src.pipeline.validation import DataValidator
    from src.reports.generators.sales import SalesReportGenerator

    logger.info("─── Sales Report ─────────────────────────────────────────")

    df = DataIngester(source="csv", path="data/raw/sales_sample.csv").load()

    df = (
        DataTransformer(df)
        .add_period_columns(date_col="order_date")
        .fill_missing(strategy="zero", columns=["revenue", "units", "cost"])
        .calculate_kpis(
            revenue_col="revenue",
            cost_col="cost",
            target_col="quota",
            units_col="units",
        )
        .add_ranking(rank_col="revenue", group_by="region", label="rank_in_region")
        .add_rolling_average(col="revenue", window=3, label="revenue_3m_avg")
        .run()
    )

    result = (
        DataValidator(df)
        .require_columns(["order_date", "revenue", "region", "product"])
        .expect_no_nulls(["revenue", "region"])
        .expect_positive(["revenue", "units"])
        .expect_unique(["order_id"])
        .run()
    )

    logger.info(result.summary())

    generator = SalesReportGenerator(
        df,
        title="Sales Executive Report — FY 2024",
        metadata=result,
    )
    output_path = generator.build(output_dir="reports/output")
    logger.info("Sales report ready: %s", output_path)
    return output_path


def run_finance_report() -> Path:
    from src.pipeline.transform import DataTransformer
    from src.pipeline.validation import DataValidator
    from src.reports.generators.finance import FinanceReportGenerator

    logger.info("─── Finance Report ───────────────────────────────────────")

    # Synthetic P&L data
    records = [
        {"date": f"2024-{m:02d}-01", "category": cat, "type": t, "amount": amt, "budget": bdg, "department": dept}
        for m, (cat, t, amt, bdg, dept) in [
            (1, ("Revenue - Products", "revenue", 320000, 300000, "Sales")),
            (1, ("Revenue - Services", "revenue", 85000, 80000, "Services")),
            (1, ("COGS", "expense", -192000, -180000, "Operations")),
            (1, ("R&D", "expense", -45000, -50000, "Engineering")),
            (1, ("Sales & Marketing", "expense", -62000, -65000, "Sales")),
            (1, ("G&A", "expense", -28000, -30000, "Finance")),
            (2, ("Revenue - Products", "revenue", 345000, 310000, "Sales")),
            (2, ("Revenue - Services", "revenue", 92000, 85000, "Services")),
            (2, ("COGS", "expense", -207000, -186000, "Operations")),
            (2, ("R&D", "expense", -47000, -50000, "Engineering")),
            (2, ("Sales & Marketing", "expense", -68000, -65000, "Sales")),
            (2, ("G&A", "expense", -29000, -30000, "Finance")),
            (3, ("Revenue - Products", "revenue", 410000, 350000, "Sales")),
            (3, ("Revenue - Services", "revenue", 105000, 90000, "Services")),
            (3, ("COGS", "expense", -246000, -210000, "Operations")),
            (3, ("R&D", "expense", -52000, -50000, "Engineering")),
            (3, ("Sales & Marketing", "expense", -75000, -70000, "Sales")),
            (3, ("G&A", "expense", -31000, -30000, "Finance")),
        ]
    ]
    df = pd.DataFrame(records)

    df = (
        DataTransformer(df)
        .add_period_columns(date_col="date")
        .run()
    )

    result = (
        DataValidator(df)
        .require_columns(["date", "category", "amount", "budget"])
        .expect_row_count(1)
        .run()
    )

    generator = FinanceReportGenerator(
        df,
        title="P&L Statement — Q1 2024",
        metadata=result,
    )
    output_path = generator.build(output_dir="reports/output")
    logger.info("Finance report ready: %s", output_path)
    return output_path


def run_operations_report() -> Path:
    from src.pipeline.transform import DataTransformer
    from src.pipeline.validation import DataValidator
    from src.reports.generators.operations import OperationsReportGenerator

    logger.info("─── Operations Report ────────────────────────────────────")

    import random
    random.seed(42)
    priorities = ["P1", "P2", "P3", "P4"]
    teams = ["Platform", "Backend", "Frontend", "Data", "Security"]
    records = []
    for i in range(120):
        priority = random.choices(priorities, weights=[5, 25, 45, 25])[0]
        sla_hrs = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}[priority]
        res_hrs = round(random.uniform(sla_hrs * 0.4, sla_hrs * 1.8), 1)
        breached = res_hrs > sla_hrs
        month = random.randint(1, 6)
        records.append({
            "ticket_id": f"INC-{i+1:04d}",
            "created_date": f"2024-{month:02d}-{random.randint(1,28):02d}",
            "priority": priority,
            "team": random.choice(teams),
            "resolution_hrs": res_hrs,
            "sla_target_hrs": sla_hrs,
            "sla_breached": int(breached),
        })

    df = pd.DataFrame(records)
    df = (
        DataTransformer(df)
        .add_period_columns(date_col="created_date")
        .run()
    )

    result = (
        DataValidator(df)
        .require_columns(["ticket_id", "priority", "resolution_hrs", "sla_breached"])
        .expect_positive(["resolution_hrs"])
        .run()
    )

    generator = OperationsReportGenerator(
        df,
        title="IT Operations — SLA Report H1 2024",
        metadata=result,
    )
    output_path = generator.build(output_dir="reports/output")
    logger.info("Operations report ready: %s", output_path)
    return output_path


if __name__ == "__main__":
    Path("reports/output").mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 60)
    print("  xlsx-bi-toolkit — Demo Report Generation")
    print("=" * 60 + "\n")

    sales_path = run_sales_report()
    finance_path = run_finance_report()
    ops_path = run_operations_report()

    print("\n" + "=" * 60)
    print("  All reports generated successfully!")
    print("=" * 60)
    print(f"\n  Sales     → {sales_path}")
    print(f"  Finance   → {finance_path}")
    print(f"  Operations→ {ops_path}")
    print()
