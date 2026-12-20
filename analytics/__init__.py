"""Analytics, logging, benchmarking, and PDF report generation package."""

from typing import Any

from .data_logger import DataLogger, generate_mission_id
from .performance_metrics import MissionEvent, PerformanceMetrics

__all__ = [
    "DataLogger",
    "MissionEvent",
    "PerformanceMetrics",
    "generate_mission_id",
    "generate_pdf_report",
    "run_environment_comparison",
]


def __getattr__(name: str) -> Any:
    if name == "generate_pdf_report":
        from .report_generator import generate_pdf_report

        return generate_pdf_report
    if name == "run_environment_comparison":
        from .scenario_evaluator import run_environment_comparison

        return run_environment_comparison
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
