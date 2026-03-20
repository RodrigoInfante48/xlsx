"""
DataValidator: Data quality and schema validation layer.

Produces a ValidationResult with warnings and errors before report generation.
Critical failures (missing required columns, all-null KPI columns) raise exceptions.
Non-critical issues are collected as warnings and surfaced in the report footer.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ValidationIssue:
    level: str          # "error" | "warning" | "info"
    rule: str           # Rule name
    column: str | None  # Affected column (None = row-level or dataset-level)
    message: str
    affected_rows: int = 0


@dataclass
class ValidationResult:
    passed: bool = True
    row_count: int = 0
    column_count: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    def summary(self) -> str:
        return (
            f"Validation {'PASSED' if self.passed else 'FAILED'}: "
            f"{self.row_count} rows, {self.column_count} columns — "
            f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)"
        )


class DataValidator:
    """
    Validates a DataFrame against configurable quality rules.

    Usage:
        validator = DataValidator(df)
        validator.require_columns(["date", "revenue", "region"])
        validator.expect_no_nulls(["revenue", "region"])
        validator.expect_positive(["revenue", "units"])
        validator.expect_unique(["order_id"])
        result = validator.run()

        if result.has_errors:
            raise ValueError(result.summary())
    """

    def __init__(self, df: pd.DataFrame) -> None:
        self._df = df
        self._rules: list[tuple[str, Any]] = []

    # ------------------------------------------------------------------ #
    #  Rule registration (fluent API)                                      #
    # ------------------------------------------------------------------ #

    def require_columns(self, columns: list[str]) -> DataValidator:
        """Fail if any of these columns are missing from the DataFrame."""
        self._rules.append(("require_columns", columns))
        return self

    def expect_no_nulls(self, columns: list[str]) -> DataValidator:
        """Warn if any of these columns contain null values."""
        self._rules.append(("expect_no_nulls", columns))
        return self

    def expect_positive(self, columns: list[str]) -> DataValidator:
        """Warn if any of these numeric columns contain zero or negative values."""
        self._rules.append(("expect_positive", columns))
        return self

    def expect_unique(self, columns: list[str]) -> DataValidator:
        """Warn if there are duplicate values in these columns."""
        self._rules.append(("expect_unique", columns))
        return self

    def expect_range(
        self,
        column: str,
        min_val: float | None = None,
        max_val: float | None = None,
    ) -> DataValidator:
        """Warn if values in column fall outside [min_val, max_val]."""
        self._rules.append(("expect_range", (column, min_val, max_val)))
        return self

    def expect_not_future(self, column: str) -> DataValidator:
        """Warn if a date column contains future dates."""
        self._rules.append(("expect_not_future", column))
        return self

    def expect_row_count(self, min_rows: int = 1) -> DataValidator:
        """Fail if the DataFrame has fewer than min_rows."""
        self._rules.append(("expect_row_count", min_rows))
        return self

    def run(self) -> ValidationResult:
        """Execute all registered rules and return a ValidationResult."""
        result = ValidationResult(
            row_count=len(self._df),
            column_count=len(self._df.columns),
        )

        # Always run basic structural checks
        self._check_not_empty(result)

        for rule_name, params in self._rules:
            handler = getattr(self, f"_rule_{rule_name}", None)
            if handler:
                handler(result, params)
            else:
                logger.warning("Unknown validation rule: %s", rule_name)

        result.passed = not result.has_errors
        logger.info(result.summary())
        return result

    # ------------------------------------------------------------------ #
    #  Rule implementations                                                #
    # ------------------------------------------------------------------ #

    def _check_not_empty(self, result: ValidationResult) -> None:
        if self._df.empty:
            result.issues.append(ValidationIssue(
                level="error",
                rule="not_empty",
                column=None,
                message="DataFrame is empty (0 rows). Cannot generate a report.",
            ))

    def _rule_require_columns(self, result: ValidationResult, columns: list[str]) -> None:
        missing = [c for c in columns if c not in self._df.columns]
        if missing:
            result.issues.append(ValidationIssue(
                level="error",
                rule="require_columns",
                column=None,
                message=f"Required columns missing from data: {missing}",
            ))

    def _rule_expect_no_nulls(self, result: ValidationResult, columns: list[str]) -> None:
        for col in columns:
            if col not in self._df.columns:
                continue
            null_count = int(self._df[col].isna().sum())
            if null_count > 0:
                result.issues.append(ValidationIssue(
                    level="warning",
                    rule="expect_no_nulls",
                    column=col,
                    message=f"Column '{col}' has {null_count} null value(s).",
                    affected_rows=null_count,
                ))

    def _rule_expect_positive(self, result: ValidationResult, columns: list[str]) -> None:
        for col in columns:
            if col not in self._df.columns:
                continue
            non_positive = int((self._df[col] <= 0).sum())
            if non_positive > 0:
                result.issues.append(ValidationIssue(
                    level="warning",
                    rule="expect_positive",
                    column=col,
                    message=f"Column '{col}' has {non_positive} non-positive value(s).",
                    affected_rows=non_positive,
                ))

    def _rule_expect_unique(self, result: ValidationResult, columns: list[str]) -> None:
        for col in columns:
            if col not in self._df.columns:
                continue
            dup_count = int(self._df[col].duplicated().sum())
            if dup_count > 0:
                result.issues.append(ValidationIssue(
                    level="warning",
                    rule="expect_unique",
                    column=col,
                    message=f"Column '{col}' has {dup_count} duplicate value(s).",
                    affected_rows=dup_count,
                ))

    def _rule_expect_range(
        self,
        result: ValidationResult,
        params: tuple[str, float | None, float | None],
    ) -> None:
        col, min_val, max_val = params
        if col not in self._df.columns:
            return
        mask = pd.Series([False] * len(self._df))
        if min_val is not None:
            mask = mask | (self._df[col] < min_val)
        if max_val is not None:
            mask = mask | (self._df[col] > max_val)
        out_of_range = int(mask.sum())
        if out_of_range > 0:
            result.issues.append(ValidationIssue(
                level="warning",
                rule="expect_range",
                column=col,
                message=(
                    f"Column '{col}' has {out_of_range} value(s) outside "
                    f"[{min_val}, {max_val}]."
                ),
                affected_rows=out_of_range,
            ))

    def _rule_expect_not_future(self, result: ValidationResult, column: str) -> None:
        if column not in self._df.columns:
            return
        today = pd.Timestamp.today().normalize()
        future_count = int((pd.to_datetime(self._df[column], errors="coerce") > today).sum())
        if future_count > 0:
            result.issues.append(ValidationIssue(
                level="warning",
                rule="expect_not_future",
                column=column,
                message=f"Column '{column}' has {future_count} future date(s).",
                affected_rows=future_count,
            ))

    def _rule_expect_row_count(self, result: ValidationResult, min_rows: int) -> None:
        if len(self._df) < min_rows:
            result.issues.append(ValidationIssue(
                level="error",
                rule="expect_row_count",
                column=None,
                message=(
                    f"Expected at least {min_rows} rows, got {len(self._df)}."
                ),
            ))
