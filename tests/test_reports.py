"""Tests for report generation: builder, styles, and generators."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import xlsxwriter

from src.reports.builder import ReportBuilder
from src.reports.styles import PALETTE, register_formats
from src.reports.generators.sales import SalesReportGenerator
from src.reports.generators.finance import FinanceReportGenerator
from src.reports.generators.operations import OperationsReportGenerator
from src.reports import get_generator, REPORT_REGISTRY


# ── Fixtures ───────────────────────────────────────────────────────────── #


@pytest.fixture()
def sales_df() -> pd.DataFrame:
    return pd.DataFrame({
        "order_id": [f"ORD-{i:04d}" for i in range(1, 21)],
        "order_date": pd.date_range("2024-01-01", periods=20, freq="2W").strftime("%Y-%m-%d"),
        "region": (["North", "South", "East", "West"] * 5),
        "product": (["Widget", "Gadget", "Enterprise Suite"] * 6 + ["Widget", "Widget"]),
        "rep_name": (["Alice", "Bob", "Carol", "Dave"] * 5),
        "revenue": [12000, 9500, 45000, 8000, 15000, 11000, 38000, 7500,
                    22000, 14000, 9000, 50000, 18000, 13000, 7000, 42000,
                    25000, 16000, 11000, 60000],
        "cost":    [7200, 5700, 27000, 4800, 9000, 6600, 22800, 4500,
                    13200, 8400, 5400, 30000, 10800, 7800, 4200, 25200,
                    15000, 9600, 6600, 36000],
        "quota":   [10000, 10000, 40000, 8000, 12000, 10000, 35000, 8000,
                    20000, 12000, 8000, 45000, 15000, 12000, 8000, 40000,
                    22000, 14000, 10000, 55000],
        "units":   [10, 5, 1, 8, 12, 6, 2, 7, 18, 9, 4, 2, 14, 10, 5, 3, 20, 12, 7, 2],
        "year_month": (["2024-01"] * 5 + ["2024-02"] * 5 + ["2024-03"] * 5 + ["2024-04"] * 5),
    })


@pytest.fixture()
def finance_df() -> pd.DataFrame:
    return pd.DataFrame({
        "date": ["2024-01-01", "2024-01-01", "2024-02-01", "2024-02-01"],
        "category": ["Revenue", "COGS", "Revenue", "COGS"],
        "type": ["revenue", "expense", "revenue", "expense"],
        "amount": [300000, -180000, 320000, -192000],
        "budget": [280000, -170000, 300000, -180000],
        "department": ["Sales", "Operations", "Sales", "Operations"],
        "year_month": ["2024-01", "2024-01", "2024-02", "2024-02"],
    })


@pytest.fixture()
def ops_df() -> pd.DataFrame:
    import random
    random.seed(99)
    rows = []
    for i in range(30):
        priority = random.choice(["P1", "P2", "P3"])
        sla = {"P1": 4, "P2": 8, "P3": 24}[priority]
        res = round(random.uniform(1, sla * 1.5), 1)
        rows.append({
            "ticket_id": f"INC-{i+1:04d}",
            "created_date": f"2024-{random.randint(1,6):02d}-{random.randint(1,28):02d}",
            "priority": priority,
            "team": random.choice(["Platform", "Backend", "Frontend"]),
            "resolution_hrs": res,
            "sla_target_hrs": sla,
            "sla_breached": int(res > sla),
            "year_month": f"2024-{random.randint(1,6):02d}",
        })
    return pd.DataFrame(rows)


# ── Style registration ─────────────────────────────────────────────────── #


class TestStyles:
    def test_palette_has_required_keys(self) -> None:
        required = {"header_bg", "header_fg", "positive", "negative", "neutral", "accent"}
        assert required.issubset(PALETTE.keys())

    def test_palette_colors_are_hex(self) -> None:
        for key, val in PALETTE.items():
            assert val.startswith("#"), f"PALETTE['{key}'] is not a hex color: {val}"
            assert len(val) == 7, f"PALETTE['{key}'] is not a 6-digit hex: {val}"

    def test_register_formats_returns_dict(self, tmp_path: Path) -> None:
        wb_path = tmp_path / "test.xlsx"
        with xlsxwriter.Workbook(str(wb_path)) as wb:
            fmt = register_formats(wb)
        assert isinstance(fmt, dict)
        assert "col_header" in fmt
        assert "currency" in fmt
        assert "kpi_value" in fmt
        assert "total_number" in fmt


# ── Report registry ────────────────────────────────────────────────────── #


class TestRegistry:
    def test_registry_contains_all_types(self) -> None:
        assert "sales" in REPORT_REGISTRY
        assert "finance" in REPORT_REGISTRY
        assert "operations" in REPORT_REGISTRY

    def test_get_generator_returns_class(self) -> None:
        cls = get_generator("sales")
        assert cls is SalesReportGenerator

    def test_get_generator_raises_on_unknown(self) -> None:
        with pytest.raises(ValueError, match="Unknown report type"):
            get_generator("unknown_type")


# ── SalesReportGenerator ───────────────────────────────────────────────── #


class TestSalesReportGenerator:
    def test_builds_xlsx_file(self, sales_df: pd.DataFrame, tmp_path: Path) -> None:
        gen = SalesReportGenerator(sales_df, title="Test Sales Report")
        path = gen.build(output_dir=tmp_path)
        assert path.exists()
        assert path.suffix == ".xlsx"
        assert path.stat().st_size > 0

    def test_output_named_correctly(self, sales_df: pd.DataFrame, tmp_path: Path) -> None:
        gen = SalesReportGenerator(sales_df)
        path = gen.build(output_dir=tmp_path)
        assert "sales_executive" in path.name

    def test_creates_output_dir(self, sales_df: pd.DataFrame, tmp_path: Path) -> None:
        nested = tmp_path / "deep" / "nested" / "output"
        gen = SalesReportGenerator(sales_df)
        path = gen.build(output_dir=nested)
        assert path.exists()

    def test_kpi_computation(self, sales_df: pd.DataFrame) -> None:
        gen = SalesReportGenerator(sales_df)
        kpis = gen._compute_summary_kpis()
        assert "total_revenue" in kpis
        assert kpis["total_revenue"] == sales_df["revenue"].sum()


# ── FinanceReportGenerator ─────────────────────────────────────────────── #


class TestFinanceReportGenerator:
    def test_builds_xlsx_file(self, finance_df: pd.DataFrame, tmp_path: Path) -> None:
        gen = FinanceReportGenerator(finance_df, title="Test Finance Report")
        path = gen.build(output_dir=tmp_path)
        assert path.exists()
        assert path.stat().st_size > 0


# ── OperationsReportGenerator ──────────────────────────────────────────── #


class TestOperationsReportGenerator:
    def test_builds_xlsx_file(self, ops_df: pd.DataFrame, tmp_path: Path) -> None:
        gen = OperationsReportGenerator(ops_df, title="Test Ops Report")
        path = gen.build(output_dir=tmp_path)
        assert path.exists()
        assert path.stat().st_size > 0

    def test_sla_kpi_computation(self, ops_df: pd.DataFrame) -> None:
        gen = OperationsReportGenerator(ops_df)
        kpis = gen._compute_kpis()
        assert "total_tickets" in kpis
        assert kpis["total_tickets"] == len(ops_df)
        assert "sla_compliance_pct" in kpis
        assert 0 <= kpis["sla_compliance_pct"] <= 100
