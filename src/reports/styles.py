"""
Corporate style definitions for Excel reports.

All styles are registered with a xlsxwriter Workbook and returned as
Format objects. Import PALETTE and FONTS for use in chart configuration.
"""

from __future__ import annotations

import xlsxwriter
from xlsxwriter import Workbook

# ------------------------------------------------------------------ #
#  Color Palette                                                       #
# ------------------------------------------------------------------ #

PALETTE = {
    # Brand / structural
    "header_bg":      "#1F3864",
    "header_fg":      "#FFFFFF",
    "subheader_bg":   "#2E75B6",
    "subheader_fg":   "#FFFFFF",
    "accent":         "#2E75B6",
    "accent_light":   "#BDD7EE",

    # Data states
    "positive":       "#70AD47",
    "positive_light": "#E2EFDA",
    "negative":       "#FF0000",
    "negative_light": "#FFE0E0",
    "neutral":        "#FFB900",
    "neutral_light":  "#FFF2CC",

    # Table
    "row_alt":        "#DCE6F1",
    "total_bg":       "#D6E4BC",
    "total_fg":       "#1F3864",
    "border":         "#BDD7EE",

    # General
    "white":          "#FFFFFF",
    "light_gray":     "#F2F2F2",
    "medium_gray":    "#D9D9D9",
    "dark_gray":      "#595959",
    "black":          "#000000",
}

FONTS = {
    "default":    "Calibri",
    "title":      "Calibri",
    "body_size":  10,
    "header_size": 11,
    "title_size": 16,
    "kpi_size":   22,
}


# ------------------------------------------------------------------ #
#  Format factory                                                      #
# ------------------------------------------------------------------ #

def register_formats(workbook: Workbook) -> dict[str, xlsxwriter.format.Format]:
    """
    Register all corporate formats with the workbook and return a dict
    keyed by format name.

    Returns:
        dict mapping format name → xlsxwriter Format object
    """
    fmt = {}

    # ── Structural ─────────────────────────────────────────────────── #

    fmt["title"] = workbook.add_format({
        "font_name": FONTS["title"],
        "font_size": FONTS["title_size"],
        "bold": True,
        "font_color": PALETTE["header_bg"],
        "bottom": 2,
        "bottom_color": PALETTE["accent"],
    })

    fmt["subtitle"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": 11,
        "italic": True,
        "font_color": PALETTE["dark_gray"],
    })

    # ── Headers ────────────────────────────────────────────────────── #

    fmt["col_header"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["header_size"],
        "bold": True,
        "bg_color": PALETTE["header_bg"],
        "font_color": PALETTE["header_fg"],
        "border": 1,
        "border_color": PALETTE["header_bg"],
        "text_wrap": True,
        "align": "center",
        "valign": "vcenter",
    })

    fmt["col_header_light"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["header_size"],
        "bold": True,
        "bg_color": PALETTE["subheader_bg"],
        "font_color": PALETTE["header_fg"],
        "border": 1,
        "border_color": PALETTE["subheader_bg"],
        "align": "center",
        "valign": "vcenter",
    })

    # ── Body text ──────────────────────────────────────────────────── #

    fmt["body"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "border": 1,
        "border_color": PALETTE["border"],
        "valign": "vcenter",
    })

    fmt["body_alt"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "bg_color": PALETTE["row_alt"],
        "border": 1,
        "border_color": PALETTE["border"],
        "valign": "vcenter",
    })

    fmt["body_center"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "center",
        "valign": "vcenter",
    })

    # ── Numbers ────────────────────────────────────────────────────── #

    fmt["number"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "#,##0",
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["number_alt"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "#,##0",
        "bg_color": PALETTE["row_alt"],
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["currency"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": '$#,##0.00',
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["currency_alt"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": '$#,##0.00',
        "bg_color": PALETTE["row_alt"],
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["percent"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "0.0%",
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["percent_alt"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "0.0%",
        "bg_color": PALETTE["row_alt"],
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["percent_center"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "0.0%",
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "center",
        "valign": "vcenter",
    })

    # ── Totals ─────────────────────────────────────────────────────── #

    fmt["total_label"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "bold": True,
        "bg_color": PALETTE["total_bg"],
        "font_color": PALETTE["total_fg"],
        "border": 2,
        "border_color": PALETTE["accent"],
        "valign": "vcenter",
    })

    fmt["total_number"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "bold": True,
        "num_format": "#,##0",
        "bg_color": PALETTE["total_bg"],
        "font_color": PALETTE["total_fg"],
        "border": 2,
        "border_color": PALETTE["accent"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["total_currency"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "bold": True,
        "num_format": '$#,##0.00',
        "bg_color": PALETTE["total_bg"],
        "font_color": PALETTE["total_fg"],
        "border": 2,
        "border_color": PALETTE["accent"],
        "align": "right",
        "valign": "vcenter",
    })

    fmt["total_percent"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "bold": True,
        "num_format": "0.0%",
        "bg_color": PALETTE["total_bg"],
        "font_color": PALETTE["total_fg"],
        "border": 2,
        "border_color": PALETTE["accent"],
        "align": "right",
        "valign": "vcenter",
    })

    # ── KPI Cards ──────────────────────────────────────────────────── #

    fmt["kpi_value"] = workbook.add_format({
        "font_name": FONTS["title"],
        "font_size": FONTS["kpi_size"],
        "bold": True,
        "font_color": PALETTE["header_bg"],
        "align": "center",
        "valign": "vcenter",
        "num_format": '$#,##0',
    })

    fmt["kpi_label"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": 9,
        "font_color": PALETTE["dark_gray"],
        "align": "center",
        "valign": "vcenter",
        "italic": True,
    })

    fmt["kpi_positive"] = workbook.add_format({
        "font_name": FONTS["title"],
        "font_size": FONTS["kpi_size"],
        "bold": True,
        "font_color": PALETTE["positive"],
        "align": "center",
        "valign": "vcenter",
    })

    fmt["kpi_negative"] = workbook.add_format({
        "font_name": FONTS["title"],
        "font_size": FONTS["kpi_size"],
        "bold": True,
        "font_color": PALETTE["negative"],
        "align": "center",
        "valign": "vcenter",
    })

    # ── Dates ──────────────────────────────────────────────────────── #

    fmt["date"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "yyyy-mm-dd",
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "center",
        "valign": "vcenter",
    })

    fmt["date_alt"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": FONTS["body_size"],
        "num_format": "yyyy-mm-dd",
        "bg_color": PALETTE["row_alt"],
        "border": 1,
        "border_color": PALETTE["border"],
        "align": "center",
        "valign": "vcenter",
    })

    # ── Footer / metadata ──────────────────────────────────────────── #

    fmt["footer"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": 8,
        "italic": True,
        "font_color": PALETTE["medium_gray"],
    })

    fmt["warning"] = workbook.add_format({
        "font_name": FONTS["default"],
        "font_size": 9,
        "italic": True,
        "font_color": PALETTE["neutral"],
        "bg_color": PALETTE["neutral_light"],
        "border": 1,
        "border_color": PALETTE["neutral"],
    })

    return fmt
