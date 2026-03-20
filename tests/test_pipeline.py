"""Tests for the data pipeline: ingestion, transformation, validation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.pipeline.ingestion import DataIngester
from src.pipeline.transform import DataTransformer
from src.pipeline.validation import DataValidator

FIXTURES = Path(__file__).parent / "fixtures"


# ── Fixtures ───────────────────────────────────────────────────────────── #


@pytest.fixture()
def sample_df() -> pd.DataFrame:
    return pd.DataFrame({
        "order_id": ["A001", "A002", "A003", "A004"],
        "order_date": ["2024-01-10", "2024-02-15", "2024-03-20", "2024-04-25"],
        "region": ["North", "South", "North", "South"],
        "product": ["Widget", "Gadget", "Widget", "Widget"],
        "revenue": [1000.0, 2000.0, 1500.0, 3000.0],
        "cost": [600.0, 1200.0, 900.0, 1800.0],
        "quota": [1200.0, 1800.0, 1400.0, 2800.0],
        "units": [10, 20, 15, 30],
    })


@pytest.fixture()
def sample_csv(tmp_path: Path, sample_df: pd.DataFrame) -> Path:
    csv_path = tmp_path / "sales.csv"
    sample_df.to_csv(csv_path, index=False)
    return csv_path


# ── DataIngester ───────────────────────────────────────────────────────── #


class TestDataIngester:
    def test_load_csv(self, sample_csv: Path) -> None:
        ingester = DataIngester(source="csv", path=sample_csv)
        df = ingester.load()
        assert len(df) == 4
        assert "revenue" in df.columns

    def test_column_normalization(self, tmp_path: Path) -> None:
        df = pd.DataFrame({"Order ID": [1], "Total Revenue $": [100.0]})
        csv_path = tmp_path / "messy.csv"
        df.to_csv(csv_path, index=False)
        result = DataIngester(source="csv", path=csv_path).load()
        assert "order_id" in result.columns
        assert "total_revenue_" in result.columns

    def test_invalid_source_raises(self) -> None:
        with pytest.raises(ValueError, match="Unsupported source"):
            DataIngester(source="ftp", path="/tmp/file.csv")

    def test_missing_file_raises(self) -> None:
        with pytest.raises(FileNotFoundError):
            DataIngester(source="csv", path="/nonexistent/file.csv").load()

    def test_load_json(self, tmp_path: Path, sample_df: pd.DataFrame) -> None:
        json_path = tmp_path / "data.json"
        sample_df.to_json(json_path, orient="records", indent=2)
        df = DataIngester(source="json", path=json_path).load()
        assert len(df) == 4

    def test_load_parquet(self, tmp_path: Path, sample_df: pd.DataFrame) -> None:
        pytest.importorskip("pyarrow")
        pq_path = tmp_path / "data.parquet"
        sample_df.to_parquet(pq_path, index=False)
        df = DataIngester(source="parquet", path=pq_path).load()
        assert len(df) == 4


# ── DataTransformer ────────────────────────────────────────────────────── #


class TestDataTransformer:
    def test_add_period_columns(self, sample_df: pd.DataFrame) -> None:
        df = DataTransformer(sample_df).add_period_columns(date_col="order_date").run()
        assert "year" in df.columns
        assert "month" in df.columns
        assert "year_month" in df.columns
        assert df["year"].iloc[0] == 2024

    def test_calculate_kpis_gross_margin(self, sample_df: pd.DataFrame) -> None:
        df = (
            DataTransformer(sample_df)
            .calculate_kpis(revenue_col="revenue", cost_col="cost")
            .run()
        )
        assert "gross_profit" in df.columns
        assert "gross_margin_pct" in df.columns
        assert df["gross_profit"].iloc[0] == pytest.approx(400.0)
        assert df["gross_margin_pct"].iloc[0] == pytest.approx(40.0)

    def test_calculate_kpis_attainment(self, sample_df: pd.DataFrame) -> None:
        df = (
            DataTransformer(sample_df)
            .calculate_kpis(revenue_col="revenue", target_col="quota")
            .run()
        )
        assert "attainment_pct" in df.columns
        assert "gap_to_target" in df.columns

    def test_fill_missing_zero(self) -> None:
        df = pd.DataFrame({"revenue": [1.0, None, 3.0]})
        result = DataTransformer(df).fill_missing(strategy="zero").run()
        assert result["revenue"].iloc[1] == 0.0

    def test_fill_missing_mean(self) -> None:
        df = pd.DataFrame({"val": [2.0, None, 4.0]})
        result = DataTransformer(df).fill_missing(strategy="mean").run()
        assert result["val"].iloc[1] == pytest.approx(3.0)

    def test_add_ranking(self, sample_df: pd.DataFrame) -> None:
        df = DataTransformer(sample_df).add_ranking(rank_col="revenue").run()
        assert "rank_revenue" in df.columns
        assert df["rank_revenue"].min() == 1

    def test_add_rolling_average(self, sample_df: pd.DataFrame) -> None:
        df = DataTransformer(sample_df).add_rolling_average(col="revenue", window=2).run()
        assert "revenue_rolling_2" in df.columns

    def test_missing_date_column_skipped(self, sample_df: pd.DataFrame) -> None:
        # Should not raise, just warn
        df = DataTransformer(sample_df).add_period_columns(date_col="nonexistent").run()
        assert "year" not in df.columns

    def test_chaining(self, sample_df: pd.DataFrame) -> None:
        df = (
            DataTransformer(sample_df)
            .add_period_columns(date_col="order_date")
            .fill_missing()
            .calculate_kpis(revenue_col="revenue", cost_col="cost", target_col="quota")
            .add_ranking(rank_col="revenue")
            .run()
        )
        assert "gross_margin_pct" in df.columns
        assert "rank_revenue" in df.columns


# ── DataValidator ──────────────────────────────────────────────────────── #


class TestDataValidator:
    def test_passes_valid_data(self, sample_df: pd.DataFrame) -> None:
        result = (
            DataValidator(sample_df)
            .require_columns(["revenue", "region"])
            .expect_no_nulls(["revenue"])
            .expect_positive(["revenue"])
            .run()
        )
        assert result.passed
        assert not result.has_errors

    def test_fails_missing_required_column(self, sample_df: pd.DataFrame) -> None:
        result = (
            DataValidator(sample_df)
            .require_columns(["revenue", "nonexistent_col"])
            .run()
        )
        assert result.has_errors
        assert not result.passed

    def test_warns_on_nulls(self) -> None:
        df = pd.DataFrame({"revenue": [1.0, None, 3.0]})
        result = DataValidator(df).expect_no_nulls(["revenue"]).run()
        assert result.passed  # warnings don't fail
        assert len(result.warnings) == 1
        assert result.warnings[0].affected_rows == 1

    def test_fails_empty_dataframe(self) -> None:
        df = pd.DataFrame({"revenue": pd.Series([], dtype=float)})
        result = DataValidator(df).run()
        assert result.has_errors

    def test_row_count_check(self, sample_df: pd.DataFrame) -> None:
        result = DataValidator(sample_df).expect_row_count(100).run()
        assert result.has_errors

    def test_range_check(self) -> None:
        df = pd.DataFrame({"score": [50, 110, 75]})
        result = DataValidator(df).expect_range("score", min_val=0, max_val=100).run()
        assert any(i.rule == "expect_range" for i in result.warnings)

    def test_unique_check(self, sample_df: pd.DataFrame) -> None:
        df = sample_df.copy()
        df.loc[1, "order_id"] = df.loc[0, "order_id"]  # introduce duplicate
        result = DataValidator(df).expect_unique(["order_id"]).run()
        assert any(i.rule == "expect_unique" for i in result.warnings)

    def test_summary_string(self, sample_df: pd.DataFrame) -> None:
        result = DataValidator(sample_df).run()
        summary = result.summary()
        assert "PASSED" in summary
        assert "4 rows" in summary
