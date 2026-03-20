"""Report generation engine built on xlsxwriter."""

from .builder import ReportBuilder
from .generators.sales import SalesReportGenerator
from .generators.finance import FinanceReportGenerator
from .generators.operations import OperationsReportGenerator

REPORT_REGISTRY: dict[str, type[ReportBuilder]] = {
    "sales": SalesReportGenerator,
    "finance": FinanceReportGenerator,
    "operations": OperationsReportGenerator,
}


def get_generator(report_type: str) -> type[ReportBuilder]:
    """Look up a generator class by report type name."""
    if report_type not in REPORT_REGISTRY:
        raise ValueError(
            f"Unknown report type '{report_type}'. "
            f"Available: {sorted(REPORT_REGISTRY)}"
        )
    return REPORT_REGISTRY[report_type]


__all__ = [
    "ReportBuilder",
    "SalesReportGenerator",
    "FinanceReportGenerator",
    "OperationsReportGenerator",
    "REPORT_REGISTRY",
    "get_generator",
]
