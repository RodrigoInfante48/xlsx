"""
FinanceReportGenerator: P&L, budget vs actual, and cash flow summary report.

Sheets:
  1. Executive Summary  — Key financial KPIs + waterfall chart
  2. P&L Statement      — Income statement layout with subtotals
  3. Budget vs Actual   — Variance analysis per category + traffic lights
  4. Trend Analysis     — Monthly trend charts for revenue and expenses
"""

from __future__ import annotations

import pandas as pd

from ..builder import ReportBuilder
from ..styles import PALETTE


class FinanceReportGenerator(ReportBuilder):

    REPORT_TYPE = "finance_pl"

    def build_summary_sheet(self) -> None:
        ws = self._add_sheet("Executive Summary", tab_color=PALETTE["header_bg"])
        row = self._write_report_header(
            ws,
            subtitle="Financial Performance — P&L Summary",
            date_range=self._date_range_str(),
        )

        kpis = self._compute_kpis()
        kpi_defs = [
            ("Total Revenue",   kpis.get("total_revenue", 0),  "kpi_value"),
            ("Total Expenses",  kpis.get("total_expenses", 0), "kpi_negative"),
            ("Net Income",      kpis.get("net_income", 0),     "kpi_positive" if kpis.get("net_income", 0) >= 0 else "kpi_negative"),
            ("Net Margin %",    kpis.get("net_margin_pct", 0), "kpi_value"),
        ]

        ws.set_row(row, 36)
        ws.set_row(row + 1, 18)
        for i, (label, value, fmt_key) in enumerate(kpi_defs):
            col = i * 3
            ws.merge_range(row, col, row, col + 1, value, self._fmt[fmt_key])
            ws.merge_range(row + 1, col, row + 1, col + 1, label, self._fmt["kpi_label"])

        row += 4

        if "category" in self.df.columns and "amount" in self.df.columns:
            cat_summary = (
                self.df.groupby(["category"])["amount"].sum().reset_index()
            )
            sum_start = row + 1
            for r_idx, (_, r) in enumerate(cat_summary.iterrows()):
                ws.write(sum_start + r_idx, 0, r["category"])
                ws.write(sum_start + r_idx, 1, r["amount"])

            chart = self._create_chart("column", title="P&L by Category", y_axis="Amount ($)")
            chart.add_series({
                "name": "Amount",
                "categories": ["Executive Summary", sum_start, 0, sum_start + len(cat_summary) - 1, 0],
                "values":     ["Executive Summary", sum_start, 1, sum_start + len(cat_summary) - 1, 1],
                "fill":       {"color": PALETTE["accent"]},
            })
            chart.set_size({"width": 480, "height": 260})
            ws.insert_chart(row, 0, chart)

        self._write_validation_footer(ws, row + 20)

    def build_detail_sheet(self) -> None:
        ws = self._add_sheet("GL Detail", tab_color=PALETTE["accent_light"])
        row = self._write_report_header(
            ws,
            subtitle="General Ledger Detail",
            date_range=self._date_range_str(),
        )

        col_formats = {
            "amount": "currency",
            "budget": "currency",
            "variance": "currency",
            "variance_pct": "percent",
            "date": "date",
        }

        self._write_table(
            ws, self.df, row_start=row,
            col_formats=col_formats,
            add_total_row=True,
            freeze_row=row + 1,
            freeze_col=1,
        )

    def extra_sheets(self) -> None:
        if "budget" in self.df.columns and "amount" in self.df.columns:
            self._build_budget_vs_actual_sheet()
        if "year_month" in self.df.columns or "month" in self.df.columns:
            self._build_trend_sheet()

    def _build_budget_vs_actual_sheet(self) -> None:
        ws = self._add_sheet("Budget vs Actual", tab_color=PALETTE["neutral"])
        group_col = next(
            (c for c in ("category", "department", "cost_center") if c in self.df.columns),
            None,
        )
        if group_col is None:
            return

        bva_df = (
            self.df.groupby(group_col)[["amount", "budget"]]
            .sum()
            .reset_index()
        )
        bva_df["variance"] = bva_df["amount"] - bva_df["budget"]
        bva_df["variance_pct"] = (
            bva_df["variance"] / bva_df["budget"].replace(0, pd.NA) * 100
        ).round(1)

        row = self._write_report_header(ws, subtitle="Budget vs Actual Variance")
        data_start = row + 1
        last_row = self._write_table(
            ws, bva_df, row_start=row,
            col_formats={
                "amount": "currency",
                "budget": "currency",
                "variance": "currency",
                "variance_pct": "percent",
            },
            add_total_row=True,
            freeze_row=row + 1,
        )

        # Traffic light on variance %
        if "variance_pct" in bva_df.columns:
            var_col_idx = list(bva_df.columns).index("variance_pct")
            self._add_traffic_light(
                ws, data_start, last_row - 2, var_col_idx, -10, 0, is_percentage=False
            )

    def _build_trend_sheet(self) -> None:
        ws = self._add_sheet("Monthly Trend", tab_color=PALETTE["positive"])
        period_col = "year_month" if "year_month" in self.df.columns else "month"
        if "amount" not in self.df.columns:
            return

        trend = (
            self.df.groupby(period_col)["amount"].sum().reset_index().sort_values(period_col)
        )
        row = self._write_report_header(ws, subtitle="Monthly Amount Trend")
        data_start = row + 1

        self._write_table(
            ws, trend, row_start=row,
            col_formats={"amount": "currency"},
            freeze_row=row + 1,
        )

        chart = self._create_chart("area", title="Monthly Financial Trend", y_axis="Amount ($)")
        chart.add_series({
            "name": "Amount",
            "categories": ["Monthly Trend", data_start, 0, data_start + len(trend) - 1, 0],
            "values":     ["Monthly Trend", data_start, 1, data_start + len(trend) - 1, 1],
            "fill":       {"color": PALETTE["accent_light"]},
            "line":       {"color": PALETTE["accent"]},
        })
        chart.set_size({"width": 500, "height": 280})
        ws.insert_chart(row, len(trend.columns) + 2, chart)

    def _compute_kpis(self) -> dict:
        kpis: dict = {}
        if "amount" in self.df.columns:
            revenue_mask = self.df.get("type", pd.Series(["revenue"] * len(self.df))) == "revenue"
            expense_mask = ~revenue_mask
            kpis["total_revenue"] = self.df.loc[revenue_mask, "amount"].sum() if revenue_mask.any() else self.df["amount"].sum()
            kpis["total_expenses"] = abs(self.df.loc[expense_mask, "amount"].sum()) if expense_mask.any() else 0
            kpis["net_income"] = kpis["total_revenue"] - kpis["total_expenses"]
            kpis["net_margin_pct"] = (
                kpis["net_income"] / kpis["total_revenue"] * 100
                if kpis["total_revenue"] else 0
            )
        return kpis

    def _date_range_str(self) -> str:
        date_col = next(
            (c for c in ("date", "posting_date", "transaction_date") if c in self.df.columns),
            None,
        )
        if date_col is None:
            return ""
        try:
            dt = pd.to_datetime(self.df[date_col], errors="coerce")
            return f"{dt.min().strftime('%Y-%m-%d')} → {dt.max().strftime('%Y-%m-%d')}"
        except Exception:
            return ""
