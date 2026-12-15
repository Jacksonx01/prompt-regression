"""prompt-regression: golden-case regression tests for prompts, offline."""

from .core import (
    Case,
    CaseResult,
    Report,
    check_output,
    load_cases,
    load_outputs,
    run_with_command,
    run_with_outputs,
    similarity,
)

__version__ = "0.1.0"

__all__ = [
    "Case",
    "CaseResult",
    "Report",
    "check_output",
    "load_cases",
    "load_outputs",
    "run_with_command",
    "run_with_outputs",
    "similarity",
    "__version__",
]
