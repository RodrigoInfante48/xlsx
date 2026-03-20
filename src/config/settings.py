"""
Settings: Configuration loader for reports and pipeline.

Supports YAML config files and environment variable overrides.
Config files live in the configs/ directory.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SourceConfig:
    type: str                         # csv | json | parquet | sql | api | excel
    path: str | None = None
    connection_string: str | None = None
    query: str | None = None
    url: str | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReportConfig:
    report_type: str
    title: str
    source: SourceConfig
    output_dir: str = "reports/output"
    date_column: str = "date"
    date_from: str | None = None
    date_to: str | None = None
    kpis: list[str] = field(default_factory=list)
    dimensions: list[str] = field(default_factory=list)
    include_raw_data: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Settings:
    output_dir: str = "reports/output"
    log_level: str = "INFO"
    db_connection_string: str | None = None
    api_base_url: str | None = None

    def __post_init__(self) -> None:
        # Allow env var overrides
        self.output_dir = os.getenv("REPORT_OUTPUT_DIR", self.output_dir)
        self.log_level = os.getenv("LOG_LEVEL", self.log_level)
        self.db_connection_string = os.getenv("DB_CONNECTION_STRING", self.db_connection_string)
        self.api_base_url = os.getenv("API_BASE_URL", self.api_base_url)


def load_config(config_path: str | Path) -> ReportConfig:
    """Load a ReportConfig from a YAML file."""
    try:
        import yaml
    except ImportError as exc:
        raise ImportError(
            "PyYAML is required to load config files. "
            "Install with: pip install pyyaml"
        ) from exc

    with open(config_path) as f:
        raw = yaml.safe_load(f)

    source_raw = raw.pop("source", {})
    source = SourceConfig(**source_raw)

    return ReportConfig(source=source, **raw)
