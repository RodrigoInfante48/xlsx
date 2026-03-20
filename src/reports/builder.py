"""
ReportBuilder: Base class for all Excel report generators.

Wraps xlsxwriter with corporate defaults, helper methods for
writing tables, KPI cards, and charts. All generators extend this class.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

import pandas as pd
import xlsxwriter
from xlsxwriter import Workbook
from xlsxwriter.worksheet import Worksheet

from .styles import PALETTE, register_formats
from ..pipeline.validation import ValidationResult

logger = logging.getLogger(__name__)

# Minimum column width (chars)
MIN_COL_WIDTH = 8
# Extra padding added to auto-sized column widths
COL_WIDTH_PADDING = 2
# Maximum column width before truncation
MAX_COL_WIDTH = 45


class ReportBuilder(ABC):
    """
    Abstract base class for all report generators.

    Subclasses must implement:
        - build_summary_sheet()
        - build_detail_sheet()

    Optionally override:
        - build_charts()
        - build_raw_data_sheet()
        - extra_sheets()
    """

    REPORT_TYPE: str = "report"

    def __init__(
        self,
        df: pd.DataFrame,
        title: str = "",
        metadata: ValidationResult | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.df = df.copy()
        self.title = title or self.REPORT_TYPE.replace("_", " ").title()
        self.metadata = metadata
        self.config = config or {}
        self._workbook: Workbook | None = None
        self._fmt: dict[str, xlsxwriter.format.Format] = {}
        self._output_path: Path | None = None

    # ------------------------------------------------------------------ #
    #  Public entry point                                                  #
    # ------------------------------------------------------------------ #

    def build(self, output_dir: str | Path = "reports/output") -> Path:
        """
        Generate the Excel report and write it to disk.

        Returns:
            Path to the generated .xlsx file.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
        filename = f"{self.REPORT_TYPE}_{timestamp}.xlsx"
        self._output_path = output_dir / filename

        logger.info("Building report: %s", self._output_path)

        with xlsxwriter.Workbook(str(self._output_path)) as wb:
            self._workbook = wb
            self._fmt = register_formats(wb)
            self._configure_workbook()
            self.build_summary_sheet()
            self.build_detail_sheet()
            self.extra_sheets()
            if self.config.get("include_raw_data", False):
                self.build_raw_data_sheet()

        logger.info("Report saved: %s", self._output_path)
        return self._output_path

    # ------------------------------------------------------------------ #
    #  Abstract methods — subclasses must implement                        #
    # ------------------------------------------------------------------ #

    @abstractmethod
    def build_summary_sheet(self) -> None:
        """Build the executive summary sheet (KPIs, charts, highlights)."""

    @abstractmethod
    def build_detail_sheet(self) -> None:
        """Build the detailed data sheet (full table with filters)."""

    # ------------------------------------------------------------------ #
    #  Optional overrides                                                  #
    # ------------------------------------------------------------------ #

    def extra_sheets(self) -> None:
        """Override to add additional sheets beyond summary + detail."""

    def build_raw_data_sheet(self) -> None:
        """Write raw data to a hidden, protected sheet."""
        ws = self._add_sheet("Raw Data", tab_color=PALETTE["medium_gray"])
        ws.hide()
        self._write_dataframe(ws, self.df, row_start=0)

    # ------------------------------------------------------------------ #
    #  Helper: sheet creation                                              #
    # ------------------------------------------------------------------ #

    def _add_sheet(
        self,
        name: str,
        tab_color: str | None = None,
        zoom: int = 100,
    ) -> Worksheet:
        ws = self._workbook.add_worksheet(name)
        ws.set_zoom(zoom)
        if tab_color:
            ws.set_tab_color(tab_color)
        return ws

    # ------------------------------------------------------------------ #
    #  Helper: header block                                                #
    # ------------------------------------------------------------------ #

    def _write_report_header(
        self,
        ws: Worksheet,
        subtitle: str = "",
        date_range: str = "",
    ) -> int:
        """
        Write the standard report header (title, subtitle, date range).
        Returns the next available row index.
        """
        ws.set_row(0, 28)
        ws.write(0, 0, self.title, self._fmt["title"])
        ws.merge_range(0, 0, 0, 7, self.title, self._fmt["title"])

        row = 1
        if subtitle:
            ws.write(row, 0, subtitle, self._fmt["subtitle"])
            ws.merge_range(row, 0, row, 7, subtitle, self._fmt["subtitle"])
            row += 1

        if date_range:
            ws.write(row, 0, f"Period: {date_range}", self._fmt["subtitle"])
            row += 1

        now_str = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ws.write(row, 0, now_str, self._fmt["footer"])
        return row + 2  # blank separator row

    # ------------------------------------------------------------------ #
    #  Helper: KPI cards                                                   #
    # ------------------------------------------------------------------ #

    def _write_kpi_card(
        self,
        ws: Worksheet,
        row: int,
        col: int,
        label: str,
        value: Any,
        fmt_key: str = "kpi_value",
        delta: float | None = None,
    ) -> None:
        """
        Write a KPI card spanning 2 rows × 2 columns.
        Row 0: value  |  Row 1: label
        """
        ws.set_row(row, 36)
        ws.set_row(row + 1, 18)
        ws.merge_range(row, col, row, col + 1, value, self._fmt[fmt_key])
        ws.merge_range(row + 1, col, row + 1, col + 1, label, self._fmt["kpi_label"])

        if delta is not None:
            arrow = "▲" if delta >= 0 else "▼"
            delta_fmt = "kpi_positive" if delta >= 0 else "kpi_negative"
            delta_str = f"{arrow} {abs(delta):.1f}%"
            ws.write(row, col + 2, delta_str, self._fmt[delta_fmt])

    # ------------------------------------------------------------------ #
    #  Helper: tables                                                      #
    # ------------------------------------------------------------------ #

    def _write_table(
        self,
        ws: Worksheet,
        df: pd.DataFrame,
        row_start: int,
        col_start: int = 0,
        columns: list[str] | None = None,
        headers: list[str] | None = None,
        col_formats: dict[str, str] | None = None,
        add_total_row: bool = False,
        freeze_row: int | None = None,
        freeze_col: int | None = None,
        autofilter: bool = True,
    ) -> int:
        """
        Write a formatted table to the worksheet.

        Args:
            df: Source DataFrame.
            row_start: First row for the header.
            col_start: First column.
            columns: Subset of df columns to write (default: all).
            headers: Display names for columns (default: column names).
            col_formats: Map of column_name → format_key.
            add_total_row: Append a SUM row for numeric columns.
            freeze_row: Row to freeze panes at (0-indexed; e.g. row_start+1).
            freeze_col: Column to freeze panes at.
            autofilter: Enable autofilter on the header row.

        Returns:
            Row index after the last written row.
        """
        columns = columns or list(df.columns)
        headers = headers or [c.replace("_", " ").title() for c in columns]
        col_formats = col_formats or {}

        # Freeze panes
        if freeze_row is not None or freeze_col is not None:
            ws.freeze_panes(
                (freeze_row or 0),
                (freeze_col or 0),
            )

        # Header row
        ws.set_row(row_start, 20)
        for c_idx, (col, hdr) in enumerate(zip(columns, headers)):
            ws.write(row_start, col_start + c_idx, hdr, self._fmt["col_header"])

        # Autofilter
        if autofilter and len(df) > 0:
            ws.autofilter(
                row_start, col_start,
                row_start + len(df), col_start + len(columns) - 1,
            )

        # Data rows
        for r_idx, (_, row_data) in enumerate(df[columns].iterrows()):
            row = row_start + 1 + r_idx
            alt = r_idx % 2 == 1
            for c_idx, col in enumerate(columns):
                val = row_data[col]
                fmt_key = col_formats.get(col, "body")
                if alt and not fmt_key.endswith("_alt"):
                    fmt_key = fmt_key + "_alt" if fmt_key + "_alt" in self._fmt else fmt_key
                fmt = self._fmt.get(fmt_key, self._fmt["body"])
                # Handle NaN
                if pd.isna(val):
                    ws.write_blank(row, col_start + c_idx, None, fmt)
                else:
                    ws.write(row, col_start + c_idx, val, fmt)

        last_data_row = row_start + len(df)

        # Total row
        if add_total_row:
            total_row = last_data_row + 1
            ws.set_row(total_row, 20)
            for c_idx, col in enumerate(columns):
                if c_idx == 0:
                    ws.write(total_row, col_start, "TOTAL", self._fmt["total_label"])
                elif pd.api.types.is_numeric_dtype(df[col]):
                    ws.write(
                        total_row, col_start + c_idx,
                        df[col].sum(),
                        self._fmt["total_number"],
                    )
                else:
                    ws.write_blank(total_row, col_start + c_idx, None, self._fmt["total_label"])
            last_data_row = total_row

        # Auto-size columns
        self._autosize_columns(ws, df[columns], col_start)

        return last_data_row + 1

    # ------------------------------------------------------------------ #
    #  Helper: raw DataFrame dump                                          #
    # ------------------------------------------------------------------ #

    def _write_dataframe(
        self,
        ws: Worksheet,
        df: pd.DataFrame,
        row_start: int = 0,
        col_start: int = 0,
    ) -> None:
        """Write a DataFrame without any special formatting (for raw data sheets)."""
        for c_idx, col in enumerate(df.columns):
            ws.write(row_start, col_start + c_idx, col, self._fmt["col_header"])
        for r_idx, (_, row_data) in enumerate(df.iterrows()):
            for c_idx, val in enumerate(row_data):
                if pd.isna(val):
                    ws.write_blank(row_start + 1 + r_idx, col_start + c_idx, None)
                else:
                    ws.write(row_start + 1 + r_idx, col_start + c_idx, val)
        self._autosize_columns(ws, df, col_start)

    # ------------------------------------------------------------------ #
    #  Helper: column auto-sizing                                          #
    # ------------------------------------------------------------------ #

    def _autosize_columns(
        self,
        ws: Worksheet,
        df: pd.DataFrame,
        col_start: int = 0,
    ) -> None:
        """Set column widths based on max content length in each column."""
        for c_idx, col in enumerate(df.columns):
            header_len = len(str(col).replace("_", " ").title())
            try:
                max_data_len = df[col].astype(str).str.len().max()
                if pd.isna(max_data_len):
                    max_data_len = 0
            except Exception:
                max_data_len = 0
            width = max(MIN_COL_WIDTH, int(max(header_len, max_data_len)) + COL_WIDTH_PADDING)
            width = min(width, MAX_COL_WIDTH)
            ws.set_column(col_start + c_idx, col_start + c_idx, width)

    # ------------------------------------------------------------------ #
    #  Helper: conditional formatting                                      #
    # ------------------------------------------------------------------ #

    def _add_traffic_light(
        self,
        ws: Worksheet,
        first_row: int,
        last_row: int,
        col: int,
        low_threshold: float,
        high_threshold: float,
        is_percentage: bool = False,
    ) -> None:
        """
        Apply red/amber/green conditional formatting to a column.
        Values < low → red, low–high → amber, > high → green.
        """
        def _color_rule(operator: str, value: float, bg: str, fg: str) -> dict:
            return {
                "type": "cell",
                "criteria": operator,
                "value": value,
                "format": self._workbook.add_format({
                    "bg_color": bg,
                    "font_color": fg,
                    "bold": True,
                    "num_format": "0.0%" if is_percentage else "#,##0",
                }),
            }

        ws.conditional_format(first_row, col, last_row, col, _color_rule(
            "<", low_threshold, PALETTE["negative_light"], PALETTE["negative"]
        ))
        ws.conditional_format(first_row, col, last_row, col, _color_rule(
            "between", high_threshold,
            PALETTE["neutral_light"], PALETTE["neutral"],
        ) | {"maximum": high_threshold, "minimum": low_threshold})
        ws.conditional_format(first_row, col, last_row, col, _color_rule(
            ">=", high_threshold, PALETTE["positive_light"], PALETTE["positive"]
        ))

    # ------------------------------------------------------------------ #
    #  Helper: chart factory                                               #
    # ------------------------------------------------------------------ #

    def _create_chart(
        self,
        chart_type: str,
        title: str = "",
        x_axis: str = "",
        y_axis: str = "",
        subtype: str | None = None,
    ) -> Any:
        """Create a pre-configured chart object."""
        kwargs: dict[str, Any] = {"type": chart_type}
        if subtype:
            kwargs["subtype"] = subtype

        chart = self._workbook.add_chart(kwargs)
        if title:
            chart.set_title({"name": title, "name_font": {"bold": True, "size": 11}})
        if x_axis:
            chart.set_x_axis({"name": x_axis, "major_gridlines": {"visible": False}})
        if y_axis:
            chart.set_y_axis({
                "name": y_axis,
                "major_gridlines": {"visible": True, "line": {"color": PALETTE["medium_gray"]}},
            })
        chart.set_legend({"position": "bottom"})
        chart.set_chartarea({"border": {"none": True}})
        chart.set_plotarea({"border": {"none": True}})
        return chart

    # ------------------------------------------------------------------ #
    #  Helper: validation warnings footer                                  #
    # ------------------------------------------------------------------ #

    def _write_validation_footer(self, ws: Worksheet, row: int) -> None:
        """Write data quality warnings from the validation result."""
        if not self.metadata or not self.metadata.warnings:
            return
        ws.write(row, 0, "Data Quality Warnings:", self._fmt["warning"])
        for i, issue in enumerate(self.metadata.warnings):
            ws.write(row + 1 + i, 0, f"  ⚠ {issue.message}", self._fmt["warning"])

    # ------------------------------------------------------------------ #
    #  Workbook defaults                                                   #
    # ------------------------------------------------------------------ #

    def _configure_workbook(self) -> None:
        self._workbook.set_properties({
            "title": self.title,
            "author": "xlsx-bi-toolkit",
            "company": "BI Platform",
            "created": datetime.now(),
        })
