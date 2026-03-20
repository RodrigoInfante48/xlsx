"""
DataTransformer: Fluent ETL transformation layer.

Provides chainable methods for common BI transformations:
period columns, KPI calculations, rolling averages, rankings, etc.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

import pandas as pd

logger = logging.getLogger(__name__)


class DataTransformer:
    """
    Fluent transformation pipeline for BI DataFrames.

    Usage:
        df = (
            DataTransformer(df)
            .add_period_columns(date_col="order_date")
            .fill_missing(strategy="zero", columns=["revenue", "units"])
            .calculate_kpis(
                revenue_col="revenue",
                cost_col="cost",
                target_col="quota",
            )
            .add_ranking(group_by="region", rank_col="revenue")
            .add_rolling_average(col="revenue", window=3, group_by="product")
            .run()
        )
    """

    def __init__(self, df: pd.DataFrame) -> None:
        self._df = df.copy()
        self._steps: list[tuple[str, Callable]] = []

    # ------------------------------------------------------------------ #
    #  Fluent API                                                          #
    # ------------------------------------------------------------------ #

    def add_period_columns(self, date_col: str = "date") -> DataTransformer:
        """Extract year, quarter, month, week from a date column."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            if date_col not in df.columns:
                logger.warning("Column '%s' not found, skipping period extraction", date_col)
                return df
            dt = pd.to_datetime(df[date_col], errors="coerce")
            df = df.copy()
            df["year"] = dt.dt.year
            df["quarter"] = dt.dt.quarter
            df["month"] = dt.dt.month
            df["month_name"] = dt.dt.strftime("%b")
            df["week"] = dt.dt.isocalendar().week.astype(int)
            df["year_month"] = dt.dt.to_period("M").astype(str)
            df["year_quarter"] = "Q" + df["quarter"].astype(str) + " " + df["year"].astype(str)
            return df

        self._steps.append(("add_period_columns", _step))
        return self

    def fill_missing(
        self,
        strategy: str = "zero",
        columns: list[str] | None = None,
        fill_value: Any = None,
    ) -> DataTransformer:
        """Fill missing values. strategy: 'zero', 'mean', 'median', 'forward', 'value'."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            df = df.copy()
            target_cols = columns if columns else df.select_dtypes(include="number").columns.tolist()

            for col in target_cols:
                if col not in df.columns:
                    continue
                if strategy == "zero":
                    df[col] = df[col].fillna(0)
                elif strategy == "mean":
                    df[col] = df[col].fillna(df[col].mean())
                elif strategy == "median":
                    df[col] = df[col].fillna(df[col].median())
                elif strategy == "forward":
                    df[col] = df[col].ffill()
                elif strategy == "value":
                    df[col] = df[col].fillna(fill_value)
            return df

        self._steps.append(("fill_missing", _step))
        return self

    def calculate_kpis(
        self,
        revenue_col: str = "revenue",
        cost_col: str | None = None,
        target_col: str | None = None,
        units_col: str | None = None,
    ) -> DataTransformer:
        """Derive standard BI KPIs: gross margin, attainment %, AOV, etc."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            df = df.copy()

            if cost_col and cost_col in df.columns and revenue_col in df.columns:
                df["gross_profit"] = df[revenue_col] - df[cost_col]
                df["gross_margin_pct"] = (
                    df["gross_profit"] / df[revenue_col].replace(0, pd.NA) * 100
                ).round(2)

            if target_col and target_col in df.columns and revenue_col in df.columns:
                df["attainment_pct"] = (
                    df[revenue_col] / df[target_col].replace(0, pd.NA) * 100
                ).round(2)
                df["gap_to_target"] = df[target_col] - df[revenue_col]

            if units_col and units_col in df.columns and revenue_col in df.columns:
                df["avg_order_value"] = (
                    df[revenue_col] / df[units_col].replace(0, pd.NA)
                ).round(2)

            return df

        self._steps.append(("calculate_kpis", _step))
        return self

    def add_ranking(
        self,
        rank_col: str,
        group_by: str | list[str] | None = None,
        ascending: bool = False,
        rank_label: str | None = None,
    ) -> DataTransformer:
        """Add a rank column, optionally within groups."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            if rank_col not in df.columns:
                logger.warning("Rank column '%s' not found, skipping", rank_col)
                return df
            df = df.copy()
            label = rank_label or f"rank_{rank_col}"
            if group_by:
                df[label] = (
                    df.groupby(group_by)[rank_col]
                    .rank(ascending=ascending, method="dense")
                    .astype(int)
                )
            else:
                df[label] = df[rank_col].rank(ascending=ascending, method="dense").astype(int)
            return df

        self._steps.append(("add_ranking", _step))
        return self

    def add_rolling_average(
        self,
        col: str,
        window: int = 3,
        group_by: str | list[str] | None = None,
        label: str | None = None,
    ) -> DataTransformer:
        """Add a rolling mean column, optionally within groups (useful for time series)."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            if col not in df.columns:
                logger.warning("Column '%s' not found for rolling average", col)
                return df
            df = df.copy()
            out_col = label or f"{col}_rolling_{window}"
            if group_by:
                df[out_col] = (
                    df.groupby(group_by)[col]
                    .transform(lambda s: s.rolling(window, min_periods=1).mean())
                    .round(2)
                )
            else:
                df[out_col] = df[col].rolling(window, min_periods=1).mean().round(2)
            return df

        self._steps.append(("add_rolling_average", _step))
        return self

    def add_period_over_period(
        self,
        value_col: str,
        period_col: str = "year_month",
        group_by: str | list[str] | None = None,
        label: str | None = None,
    ) -> DataTransformer:
        """Add period-over-period growth % column."""
        def _step(df: pd.DataFrame) -> pd.DataFrame:
            if value_col not in df.columns or period_col not in df.columns:
                return df
            df = df.copy()
            out_col = label or f"{value_col}_pop_pct"
            sort_cols = ([group_by] if isinstance(group_by, str) else list(group_by or [])) + [period_col]
            df = df.sort_values(sort_cols)
            if group_by:
                df[out_col] = (
                    df.groupby(group_by)[value_col].pct_change() * 100
                ).round(2)
            else:
                df[out_col] = (df[value_col].pct_change() * 100).round(2)
            return df

        self._steps.append(("add_period_over_period", _step))
        return self

    def apply(self, func: Callable[[pd.DataFrame], pd.DataFrame], name: str = "custom") -> DataTransformer:
        """Apply a custom transformation function."""
        self._steps.append((name, func))
        return self

    def run(self) -> pd.DataFrame:
        """Execute all queued transformations and return the result."""
        df = self._df
        for name, step in self._steps:
            logger.debug("Applying transformation: %s", name)
            df = step(df)
        logger.info("Transformation complete: %d rows × %d columns", len(df), len(df.columns))
        return df
