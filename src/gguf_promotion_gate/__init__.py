"""Model-agnostic GGUF promotion gate."""

from importlib.metadata import PackageNotFoundError, version

from .config import GateThresholds, load_thresholds
from .gate import (
    compare_reports,
    mcnemar_exact,
    render_markdown_report,
    sha256_file,
    verify_sha256,
)

try:
    __version__ = version("gguf-promotion-gate")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = [
    "GateThresholds",
    "__version__",
    "compare_reports",
    "load_thresholds",
    "mcnemar_exact",
    "render_markdown_report",
    "sha256_file",
    "verify_sha256",
]
