"""
CLI entry point for xlsx-bi-toolkit.

Usage:
    python -m src.cli report --type sales --config configs/sales_monthly.yaml
    python -m src.cli report --type sales --source data/raw/sales.csv
    python -m src.cli validate --source data/raw/sales.csv
    python -m src.cli list-reports
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path


def _setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cmd_report(args: argparse.Namespace) -> int:
    """Generate a report from a config file or direct arguments."""
    from .pipeline.ingestion import DataIngester
    from .pipeline.transform import DataTransformer
    from .pipeline.validation import DataValidator
    from .reports import get_generator

    _setup_logging(args.log_level)
    logger = logging.getLogger("cli.report")

    # Determine source
    if args.config:
        from .config.settings import load_config
        cfg = load_config(args.config)
        source_kwargs = {
            "source": cfg.source.type,
            "path": cfg.source.path,
            "connection_string": cfg.source.connection_string,
            "query": cfg.source.query,
            "url": cfg.source.url,
        }
        report_type = cfg.report_type
        output_dir = cfg.output_dir
        title = cfg.title
    else:
        if not args.source:
            print("ERROR: --source or --config is required.", file=sys.stderr)
            return 1
        source_kwargs = {"source": _infer_source_type(args.source), "path": args.source}
        report_type = args.type
        output_dir = args.output or "reports/output"
        title = ""

    # 1. Ingest
    logger.info("Loading data...")
    ingester = DataIngester(**{k: v for k, v in source_kwargs.items() if v is not None})
    df = ingester.load()

    # 2. Transform
    logger.info("Transforming data...")
    date_col = next(
        (c for c in ("date", "order_date", "invoice_date", "created_date") if c in df.columns),
        None,
    )
    transformer = DataTransformer(df).fill_missing()
    if date_col:
        transformer = transformer.add_period_columns(date_col=date_col)
    df = transformer.run()

    # 3. Validate
    logger.info("Validating data...")
    validator = DataValidator(df).expect_row_count(1)
    result = validator.run()
    if result.has_errors:
        for err in result.errors:
            logger.error("Validation error: %s", err.message)
        return 1
    for warn in result.warnings:
        logger.warning("Data warning: %s", warn.message)

    # 4. Generate report
    logger.info("Generating %s report...", report_type)
    GeneratorClass = get_generator(report_type)
    generator = GeneratorClass(df, title=title, metadata=result)
    output_path = generator.build(output_dir=output_dir)

    print(f"\n✓ Report generated: {output_path}")
    print(f"  Rows processed : {result.row_count:,}")
    print(f"  Columns        : {result.column_count}")
    if result.warnings:
        print(f"  Warnings       : {len(result.warnings)} (see report footer)")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Validate a data file and print quality report."""
    from .pipeline.ingestion import DataIngester
    from .pipeline.validation import DataValidator

    _setup_logging(args.log_level)

    source_type = _infer_source_type(args.source)
    ingester = DataIngester(source=source_type, path=args.source)
    df = ingester.load()

    validator = (
        DataValidator(df)
        .expect_row_count(1)
        .expect_no_nulls(df.select_dtypes("number").columns.tolist())
    )
    result = validator.run()

    print(result.summary())
    for issue in result.issues:
        icon = "✗" if issue.level == "error" else "⚠"
        print(f"  {icon} [{issue.level.upper()}] {issue.message}")

    return 0 if result.passed else 1


def cmd_list_reports(_args: argparse.Namespace) -> int:
    """List all available report types."""
    from .reports import REPORT_REGISTRY

    print("Available report types:")
    for name, cls in sorted(REPORT_REGISTRY.items()):
        print(f"  {name:<20} {cls.__name__}")
    return 0


def _infer_source_type(path: str) -> str:
    suffix = Path(path).suffix.lower()
    return {
        ".csv": "csv", ".tsv": "csv",
        ".json": "json", ".jsonl": "jsonl",
        ".parquet": "parquet", ".pq": "parquet",
        ".xlsx": "excel", ".xls": "excel",
    }.get(suffix, "csv")


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="xlsx-bi-toolkit",
        description="BI Reporting & Data Engineering Toolkit",
    )
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    subparsers = parser.add_subparsers(dest="command", required=True)

    # report
    report_p = subparsers.add_parser("report", help="Generate an Excel report")
    report_p.add_argument("--type", "-t", default="sales", help="Report type (sales, finance, operations)")
    report_p.add_argument("--source", "-s", help="Path to input data file")
    report_p.add_argument("--config", "-c", help="Path to report config YAML")
    report_p.add_argument("--output", "-o", help="Output directory (default: reports/output)")
    report_p.set_defaults(func=cmd_report)

    # validate
    val_p = subparsers.add_parser("validate", help="Validate a data file")
    val_p.add_argument("--source", "-s", required=True, help="Path to data file")
    val_p.set_defaults(func=cmd_validate)

    # list-reports
    list_p = subparsers.add_parser("list-reports", help="List available report types")
    list_p.set_defaults(func=cmd_list_reports)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
