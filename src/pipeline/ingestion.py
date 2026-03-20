"""
DataIngester: Unified data loading from multiple sources.

Supports CSV, JSON, Parquet, SQL databases, REST APIs, and Excel files.
All methods return a pandas DataFrame with consistent dtypes and column naming.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class IngestionConfig:
    source: str
    path: str | None = None
    connection_string: str | None = None
    query: str | None = None
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    sheet_name: str | int = 0
    encoding: str = "utf-8"
    separator: str = ","


class DataIngester:
    """
    Loads data from heterogeneous sources into a unified pandas DataFrame.

    Usage:
        ingester = DataIngester(source="csv", path="data/raw/sales.csv")
        df = ingester.load()

        ingester = DataIngester(
            source="sql",
            connection_string="postgresql://...",
            query="SELECT * FROM sales WHERE date >= '2024-01-01'"
        )
        df = ingester.load()
    """

    SUPPORTED_SOURCES = {"csv", "json", "jsonl", "parquet", "sql", "api", "excel"}

    def __init__(
        self,
        source: str,
        path: str | Path | None = None,
        connection_string: str | None = None,
        query: str | None = None,
        url: str | None = None,
        **kwargs: Any,
    ) -> None:
        if source not in self.SUPPORTED_SOURCES:
            raise ValueError(
                f"Unsupported source '{source}'. "
                f"Choose from: {sorted(self.SUPPORTED_SOURCES)}"
            )
        self.config = IngestionConfig(
            source=source,
            path=str(path) if path else None,
            connection_string=connection_string,
            query=query,
            url=url,
            **{k: v for k, v in kwargs.items() if hasattr(IngestionConfig, k)},
        )

    def load(self) -> pd.DataFrame:
        """Load data from the configured source and return a DataFrame."""
        loader_map = {
            "csv": self._load_csv,
            "json": self._load_json,
            "jsonl": self._load_jsonl,
            "parquet": self._load_parquet,
            "sql": self._load_sql,
            "api": self._load_api,
            "excel": self._load_excel,
        }
        loader = loader_map[self.config.source]
        logger.info("Loading data from source='%s'", self.config.source)
        df = loader()
        df = self._normalize_column_names(df)
        logger.info("Loaded %d rows × %d columns", len(df), len(df.columns))
        return df

    # ------------------------------------------------------------------ #
    #  Private loaders                                                     #
    # ------------------------------------------------------------------ #

    def _load_csv(self) -> pd.DataFrame:
        path = self._require_path()
        return pd.read_csv(
            path,
            sep=self.config.separator,
            encoding=self.config.encoding,
            low_memory=False,
        )

    def _load_json(self) -> pd.DataFrame:
        path = self._require_path()
        return pd.read_json(path, encoding=self.config.encoding)

    def _load_jsonl(self) -> pd.DataFrame:
        path = self._require_path()
        records = []
        with open(path, encoding=self.config.encoding) as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return pd.DataFrame(records)

    def _load_parquet(self) -> pd.DataFrame:
        path = self._require_path()
        return pd.read_parquet(path)

    def _load_sql(self) -> pd.DataFrame:
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:
            raise ImportError(
                "sqlalchemy is required for SQL sources. "
                "Install with: pip install sqlalchemy"
            ) from exc

        if not self.config.connection_string:
            raise ValueError("connection_string is required for source='sql'")
        if not self.config.query:
            raise ValueError("query is required for source='sql'")

        engine = create_engine(self.config.connection_string)
        with engine.connect() as conn:
            return pd.read_sql(text(self.config.query), conn)

    def _load_api(self) -> pd.DataFrame:
        try:
            import requests
        except ImportError as exc:
            raise ImportError(
                "requests is required for API sources. "
                "Install with: pip install requests"
            ) from exc

        if not self.config.url:
            raise ValueError("url is required for source='api'")

        response = requests.get(
            self.config.url,
            headers=self.config.headers,
            params=self.config.params,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        if isinstance(data, list):
            return pd.DataFrame(data)
        if isinstance(data, dict):
            # Try common wrapper keys
            for key in ("data", "results", "items", "records"):
                if key in data and isinstance(data[key], list):
                    return pd.DataFrame(data[key])
            return pd.DataFrame([data])

        raise ValueError(f"Unexpected API response structure: {type(data)}")

    def _load_excel(self) -> pd.DataFrame:
        path = self._require_path()
        return pd.read_excel(
            path,
            sheet_name=self.config.sheet_name,
            engine="openpyxl",
        )

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    def _require_path(self) -> Path:
        if not self.config.path:
            raise ValueError(f"path is required for source='{self.config.source}'")
        p = Path(self.config.path)
        if not p.exists():
            raise FileNotFoundError(f"Data file not found: {p}")
        return p

    @staticmethod
    def _normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
        """Lowercase, strip whitespace, replace spaces/special chars with underscore."""
        df = df.copy()
        df.columns = (
            df.columns.str.strip()
            .str.lower()
            .str.replace(r"[^a-z0-9_]", "_", regex=True)
            .str.replace(r"_+", "_", regex=True)
            .str.strip("_")
        )
        return df
