"""
SalesReportGenerator: Revenue, pipeline, and quota attainment report.

Sheets:
  1. Executive Summary  — KPI scorecards + revenue trend chart
  2. By Region          — Revenue breakdown by region + bar chart
  3. By Product         — Product mix table + pie chart
  4. Rep Performance    — Individual rep attainment table + traffic lights
  5. Detail             — Full transaction-level data with autofilter
"""

from __future__ import annotations

import pandas as pd

from ..builder import ReportBuilder
from ..styles import PALETTE


class SalesReportGenerator(ReportBuilder):

    REPORT_TYPE = "sales_executive"

    # ------------------------------------------------------------------ #
    #  Required: summary sheet                                             #
    # ------------------------------------------------------------------ #

    def build_summary_sheet(self) -> None:
        ws = self._add_sheet("Executive Summary", tab_color=PALETTE["header_bg"])

        row = self._write_report_header(
            ws,
            subtitle="Sales Performance — Executive Summary",
            date_range=self._date_range_str(),
        )

        # KPI cards
        kpis = self._compute_summary_kpis()
        ws.set_row(row, 36)
        ws.set_row(row + 1, 18)

        kpi_defs = [
            ("Total Revenue",     kpis.get("total_revenue", 0),     "kpi_value"),
            ("Quota Attainment",  kpis.get("attainment_pct", 0),    "kpi_positive" if kpis.get("attainment_pct", 0) >= 100 else "kpi_negative"),
            ("Gross Margin %",    kpis.get("gross_margin_pct", 0),  "kpi_value"),
            ("Total Units",       kpis.get("total_units", 0),       "kpi_value"),
        ]

        for i, (label, value, fmt_key) in enumerate(kpi_defs):
            col = i * 3
            ws.merge_range(row, col, row, col + 1, value, self._fmt[fmt_key])
            ws.merge_range(row + 1, col, row + 1, col + 1, label, self._fmt["kpi_label"])

        row += 4

        # Revenue trend chart (if period data available)
        if "year_month" in self.df.columns and "revenue" in self.df.columns:
            trend = (
                self.df.groupby("year_month", sort=True)["revenue"]
                .sum()
                .reset_index()
            )
            chart_row = row
            trend_start = row + 2
            for r_idx, (_, r) in enumerate(trend.iterrows()):
                ws.write(trend_start + r_idx, 0, r["year_month"])
                ws.write(trend_start + r_idx, 1, r["revenue"])

            chart = self._create_chart(
                "line",
                title="Monthly Revenue Trend",
                x_axis="Month",
                y_axis="Revenue ($)",
            )
            chart.add_series({
                "name":       "Revenue",
                "categories": ["Executive Summary", trend_start, 0, trend_start + len(trend) - 1, 0],
                "values":     ["Executive Summary", trend_start, 1, trend_start + len(trend) - 1, 1],
                "line":       {"color": PALETTE["accent"], "width": 2.5},
                "marker":     {"type": "circle", "size": 5, "fill": {"color": PALETTE["accent"]}},
            })
            chart.set_size({"width": 480, "height": 240})
            ws.insert_chart(chart_row, 0, chart, {"x_offset": 0, "y_offset": 5})
            row = trend_start + len(trend) + 2

        self._write_validation_footer(ws, row + 2)

    # ------------------------------------------------------------------ #
    #  Required: detail sheet                                              #
    # ------------------------------------------------------------------ #

    def build_detail_sheet(self) -> None:
        ws = self._add_sheet("Transaction Detail", tab_color=PALETTE["accent_light"])

        row = self._write_report_header(
            ws,
            subtitle="Full Transaction Detail",
            date_range=self._date_range_str(),
        )

        display_cols = [c for c in self.df.columns if c not in (
            "year", "quarter", "week", "year_quarter"
        )]

        col_formats = self._infer_column_formats(display_cols)

        self._write_table(
            ws,
            self.df,
            row_start=row,
            columns=display_cols,
            col_formats=col_formats,
            add_total_row=True,
            freeze_row=row + 1,
            freeze_col=1,
            autofilter=True,
        )

    # ------------------------------------------------------------------ #
    #  Extra sheets                                                        #
    # ------------------------------------------------------------------ #

    def extra_sheets(self) -> None:
        self._build_region_sheet()
        self._build_product_sheet()
        if "rep_name" in self.df.columns or "salesperson" in self.df.columns:
            self._build_rep_sheet()

    def _build_region_sheet(self) -> None:
        region_col = next(
            (c for c in ("region", "territory", "market") if c in self.df.columns),
            None,
        )
        if region_col is None or "revenue" not in self.df.columns:
            return

        ws = self._add_sheet("By Region", tab_color=PALETTE["accent"])

        agg: dict[str, str | list] = {"revenue": "sum"}
        if "quota" in self.df.columns:
            agg["quota"] = "sum"
        if "units" in self.df.columns:
            agg["units"] = "sum"

        region_df = (
            self.df.groupby(region_col)
            .agg(agg)
            .reset_index()
            .sort_values("revenue", ascending=False)
        )

        if "quota" in region_df.columns:
            region_df["attainment_pct"] = (
                region_df["revenue"] / region_df["quota"].replace(0, pd.NA) * 100
            ).round(1)

        row = self._write_report_header(ws, subtitle="Revenue by Region")

        data_start = row + 1
        last_row = self._write_table(
            ws,
            region_df,
            row_start=row,
            col_formats={
                "revenue": "currency",
                "quota": "currency",
                "units": "number",
                "attainment_pct": "percent",
            },
            add_total_row=True,
            freeze_row=row + 1,
        )

        # Bar chart
        if len(region_df) > 0:
            chart = self._create_chart("bar", title="Revenue by Region", y_axis="Revenue ($)")
            chart.add_series({
                "name":       "Revenue",
                "categories": ["By Region", data_start, 0, data_start + len(region_df) - 1, 0],
                "values":     ["By Region", data_start, 1, data_start + len(region_df) - 1, 1],
                "fill":       {"color": PALETTE["accent"]},
                "gap":        80,
            })
            chart.set_size({"width": 420, "height": 280})
            ws.insert_chart(row, len(region_df.columns) + 2, chart)

        if "attainment_pct" in region_df.columns:
            att_col_idx = list(region_df.columns).index("attainment_pct")
            self._add_traffic_light(
                ws, data_start, last_row - 2, att_col_idx, 80, 100, is_percentage=False
            )

    def _build_product_sheet(self) -> None:
        product_col = next(
            (c for c in ("product", "product_name", "sku", "category") if c in self.df.columns),
            None,
        )
        if product_col is None or "revenue" not in self.df.columns:
            return

        ws = self._add_sheet("By Product", tab_color=PALETTE["accent_light"])

        agg: dict[str, str] = {"revenue": "sum"}
        if "units" in self.df.columns:
            agg["units"] = "sum"
        if "gross_profit" in self.df.columns:
            agg["gross_profit"] = "sum"

        product_df = (
            self.df.groupby(product_col)
            .agg(agg)
            .reset_index()
            .sort_values("revenue", ascending=False)
        )
        product_df["revenue_share_pct"] = (
            product_df["revenue"] / product_df["revenue"].sum() * 100
        ).round(1)

        row = self._write_report_header(ws, subtitle="Revenue by Product")
        data_start = row + 1
        self._write_table(
            ws, product_df, row_start=row,
            col_formats={
                "revenue": "currency",
                "units": "number",
                "gross_profit": "currency",
                "revenue_share_pct": "percent_center",
            },
            add_total_row=True,
            freeze_row=row + 1,
        )

        # Pie chart (top 8 products)
        top_n = min(8, len(product_df))
        chart = self._create_chart("pie", title="Revenue Mix (Top Products)")
        chart.add_series({
            "name":       "Revenue",
            "categories": ["By Product", data_start, 0, data_start + top_n - 1, 0],
            "values":     ["By Product", data_start, 1, data_start + top_n - 1, 1],
            "data_labels": {"percentage": True, "category": True},
        })
        chart.set_size({"width": 400, "height": 300})
        ws.insert_chart(row, len(product_df.columns) + 2, chart)

    def _build_rep_sheet(self) -> None:
        rep_col = next(
            (c for c in ("rep_name", "salesperson", "sales_rep") if c in self.df.columns),
            None,
        )
        if rep_col is None or "revenue" not in self.df.columns:
            return

        ws = self._add_sheet("Rep Performance", tab_color=PALETTE["positive"])

        agg: dict[str, str] = {"revenue": "sum"}
        if "quota" in self.df.columns:
            agg["quota"] = "sum"
        if "units" in self.df.columns:
            agg["units"] = "sum"

        rep_df = (
            self.df.groupby(rep_col)
            .agg(agg)
            .reset_index()
            .sort_values("revenue", ascending=False)
        )
        if "quota" in rep_df.columns:
            rep_df["attainment_pct"] = (
                rep_df["revenue"] / rep_df["quota"].replace(0, pd.NA) * 100
            ).round(1)

        row = self._write_report_header(ws, subtitle="Sales Rep Performance")
        data_start = row + 1
        last_row = self._write_table(
            ws, rep_df, row_start=row,
            col_formats={
                "revenue": "currency",
                "quota": "currency",
                "units": "number",
                "attainment_pct": "percent",
            },
            add_total_row=True,
            freeze_row=row + 1,
        )

        if "attainment_pct" in rep_df.columns:
            att_col_idx = list(rep_df.columns).index("attainment_pct")
            self._add_traffic_light(
                ws, data_start, last_row - 2, att_col_idx, 80, 100, is_percentage=False
            )

    # ------------------------------------------------------------------ #
    #  Private utilities                                                   #
    # ------------------------------------------------------------------ #

    def _compute_summary_kpis(self) -> dict:
        kpis: dict = {}
        if "revenue" in self.df.columns:
            kpis["total_revenue"] = self.df["revenue"].sum()
        if "units" in self.df.columns:
            kpis["total_units"] = int(self.df["units"].sum())
        if "quota" in self.df.columns and "revenue" in self.df.columns:
            total_quota = self.df["quota"].sum()
            kpis["attainment_pct"] = (
                kpis.get("total_revenue", 0) / total_quota * 100
                if total_quota else 0
            )
        if "gross_margin_pct" in self.df.columns:
            kpis["gross_margin_pct"] = self.df["gross_margin_pct"].mean()
        return kpis

    def _date_range_str(self) -> str:
        date_col = next(
            (c for c in ("date", "order_date", "invoice_date") if c in self.df.columns),
            None,
        )
        if date_col is None:
            return ""
        try:
            dt = pd.to_datetime(self.df[date_col], errors="coerce")
            return f"{dt.min().strftime('%Y-%m-%d')} → {dt.max().strftime('%Y-%m-%d')}"
        except Exception:
            return ""

    def _infer_column_formats(self, columns: list[str]) -> dict[str, str]:
        """Heuristically assign format keys based on column names."""
        fmt_map = {}
        for col in columns:
            cl = col.lower()
            if any(k in cl for k in ("revenue", "amount", "cost", "price", "profit", "quota", "value")):
                fmt_map[col] = "currency"
            elif any(k in cl for k in ("pct", "percent", "rate", "margin", "attainment", "share")):
                fmt_map[col] = "percent"
            elif any(k in cl for k in ("units", "qty", "quantity", "count", "rank")):
                fmt_map[col] = "number"
            elif any(k in cl for k in ("date", "day", "timestamp")):
                fmt_map[col] = "date"
        return fmt_map
