"""Model-agnostic GGUF promotion gate."""

from .config import GateThresholds, load_thresholds
from .gate import (
    compare_reports,
    mcnemar_exact,
    render_markdown_report,
    sha256_file,
    verify_sha256,
)

__all__ = [
    "GateThresholds",
    "compare_reports",
    "load_thresholds",
    "mcnemar_exact",
    "render_markdown_report",
    "sha256_file",
    "verify_sha256",
]
