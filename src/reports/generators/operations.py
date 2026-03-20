"""
OperationsReportGenerator: SLA compliance, capacity, and process efficiency report.

Sheets:
  1. Executive Summary  — SLA KPI scorecards + compliance trend
  2. SLA Detail         — Ticket/task level SLA performance with traffic lights
  3. Capacity           — Team/resource utilization breakdown
  4. Trend              — Daily/weekly compliance trend chart
"""

from __future__ import annotations

import pandas as pd

from ..builder import ReportBuilder
from ..styles import PALETTE


class OperationsReportGenerator(ReportBuilder):

    REPORT_TYPE = "operations_sla"

    def build_summary_sheet(self) -> None:
        ws = self._add_sheet("Executive Summary", tab_color=PALETTE["header_bg"])
        row = self._write_report_header(
            ws,
            subtitle="Operations Performance — SLA Summary",
            date_range=self._date_range_str(),
        )

        kpis = self._compute_kpis()
        kpi_defs = [
            ("SLA Compliance %",   kpis.get("sla_compliance_pct", 0),  "kpi_positive" if kpis.get("sla_compliance_pct", 0) >= 95 else "kpi_negative"),
            ("Avg Resolution (h)", kpis.get("avg_resolution_hrs", 0),  "kpi_value"),
            ("Total Tickets",      kpis.get("total_tickets", 0),       "kpi_value"),
            ("P1 Breaches",        kpis.get("p1_breaches", 0),         "kpi_negative" if kpis.get("p1_breaches", 0) > 0 else "kpi_positive"),
        ]

        ws.set_row(row, 36)
        ws.set_row(row + 1, 18)
        for i, (label, value, fmt_key) in enumerate(kpi_defs):
            col = i * 3
            ws.merge_range(row, col, row, col + 1, value, self._fmt[fmt_key])
            ws.merge_range(row + 1, col, row + 1, col + 1, label, self._fmt["kpi_label"])

        row += 4

        if "priority" in self.df.columns:
            p_summary = (
                self.df.groupby("priority")
                .size()
                .reset_index(name="count")
            )
            data_start = row + 2
            for r_idx, (_, r) in enumerate(p_summary.iterrows()):
                ws.write(data_start + r_idx, 0, r["priority"])
                ws.write(data_start + r_idx, 1, r["count"])

            chart = self._create_chart("doughnut", title="Tickets by Priority")
            chart.add_series({
                "name": "Count",
                "categories": ["Executive Summary", data_start, 0, data_start + len(p_summary) - 1, 0],
                "values":     ["Executive Summary", data_start, 1, data_start + len(p_summary) - 1, 1],
                "data_labels": {"percentage": True, "category": True},
            })
            chart.set_size({"width": 380, "height": 260})
            ws.insert_chart(row, 0, chart)

        self._write_validation_footer(ws, row + 20)

    def build_detail_sheet(self) -> None:
        ws = self._add_sheet("Ticket Detail", tab_color=PALETTE["accent_light"])
        row = self._write_report_header(
            ws,
            subtitle="Ticket-Level Detail",
            date_range=self._date_range_str(),
        )

        col_formats = {
            "resolution_hrs": "number",
            "sla_target_hrs": "number",
            "sla_breach": "body_center",
            "created_date": "date",
            "resolved_date": "date",
        }

        last_row = self._write_table(
            ws, self.df, row_start=row,
            col_formats=col_formats,
            add_total_row=False,
            freeze_row=row + 1,
            freeze_col=1,
        )

        # Traffic light on SLA breach
        if "sla_compliance_pct" in self.df.columns:
            col_idx = list(self.df.columns).index("sla_compliance_pct")
            self._add_traffic_light(ws, row + 1, last_row - 1, col_idx, 80, 95)

    def extra_sheets(self) -> None:
        if "team" in self.df.columns or "assignee" in self.df.columns:
            self._build_capacity_sheet()
        self._build_trend_sheet()

    def _build_capacity_sheet(self) -> None:
        ws = self._add_sheet("Capacity", tab_color=PALETTE["accent"])
        group_col = "team" if "team" in self.df.columns else "assignee"

        agg: dict[str, str] = {}
        for col in ("resolution_hrs", "count"):
            if col in self.df.columns:
                agg[col] = "sum" if col == "resolution_hrs" else "count"

        cap_df = (
            self.df.groupby(group_col)
            .agg(total_tickets=("priority", "count"))
            .reset_index()
            .sort_values("total_tickets", ascending=False)
        )
        if "resolution_hrs" in self.df.columns:
            hrs = self.df.groupby(group_col)["resolution_hrs"].mean().round(1).reset_index()
            hrs.columns = [group_col, "avg_resolution_hrs"]
            cap_df = cap_df.merge(hrs, on=group_col, how="left")

        row = self._write_report_header(ws, subtitle="Team Capacity & Workload")
        data_start = row + 1
        self._write_table(
            ws, cap_df, row_start=row,
            col_formats={"total_tickets": "number", "avg_resolution_hrs": "number"},
            add_total_row=True,
            freeze_row=row + 1,
        )

        chart = self._create_chart("column", title="Tickets by Team", y_axis="Count")
        chart.add_series({
            "name": "Tickets",
            "categories": ["Capacity", data_start, 0, data_start + len(cap_df) - 1, 0],
            "values":     ["Capacity", data_start, 1, data_start + len(cap_df) - 1, 1],
            "fill":       {"color": PALETTE["accent"]},
        })
        chart.set_size({"width": 420, "height": 260})
        ws.insert_chart(row, len(cap_df.columns) + 2, chart)

    def _build_trend_sheet(self) -> None:
        period_col = next(
            (c for c in ("year_month", "week", "month") if c in self.df.columns),
            None,
        )
        if period_col is None:
            return

        ws = self._add_sheet("Trend", tab_color=PALETTE["positive"])
        trend = (
            self.df.groupby(period_col)
            .agg(total_tickets=("priority", "count"))
            .reset_index()
            .sort_values(period_col)
        )

        row = self._write_report_header(ws, subtitle="Ticket Volume Trend")
        data_start = row + 1
        self._write_table(
            ws, trend, row_start=row,
            col_formats={"total_tickets": "number"},
            freeze_row=row + 1,
        )

        chart = self._create_chart("line", title="Ticket Volume Over Time", y_axis="Tickets")
        chart.add_series({
            "name": "Tickets",
            "categories": ["Trend", data_start, 0, data_start + len(trend) - 1, 0],
            "values":     ["Trend", data_start, 1, data_start + len(trend) - 1, 1],
            "line":       {"color": PALETTE["accent"], "width": 2},
            "marker":     {"type": "circle", "size": 5},
        })
        chart.set_size({"width": 500, "height": 280})
        ws.insert_chart(row, len(trend.columns) + 2, chart)

    def _compute_kpis(self) -> dict:
        kpis: dict = {}
        kpis["total_tickets"] = len(self.df)
        if "sla_breached" in self.df.columns:
            kpis["sla_compliance_pct"] = (
                (1 - self.df["sla_breached"].mean()) * 100
            )
            if "priority" in self.df.columns:
                p1 = self.df[self.df["priority"].str.upper() == "P1"]
                kpis["p1_breaches"] = int(p1["sla_breached"].sum()) if not p1.empty else 0
        if "resolution_hrs" in self.df.columns:
            kpis["avg_resolution_hrs"] = round(self.df["resolution_hrs"].mean(), 1)
        return kpis

    def _date_range_str(self) -> str:
        date_col = next(
            (c for c in ("created_date", "date", "opened_at") if c in self.df.columns),
            None,
        )
        if date_col is None:
            return ""
        try:
            dt = pd.to_datetime(self.df[date_col], errors="coerce")
            return f"{dt.min().strftime('%Y-%m-%d')} → {dt.max().strftime('%Y-%m-%d')}"
        except Exception:
            return ""
