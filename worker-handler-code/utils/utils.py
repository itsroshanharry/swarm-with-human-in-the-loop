# utils.py
"""Utility functions for logging and user interaction."""

import json
from utils.config import TRACE_FILE, CODE_FILE


def log_trace(entry: str) -> None:
    """Log trace entries to the trace file.
    
    Args:
        entry: The trace entry to log
    """
    with open(TRACE_FILE, "a", encoding="utf-8") as f:
        f.write(entry.strip() + "\n\n")


def log_code(code) -> None:
    """Log developer code to the code file.
    
    Args:
        code: The code to log (can be dict or string)
    """
    with open(CODE_FILE, "a", encoding="utf-8") as f:
        f.write("=== Developer Code ===\n")
        if isinstance(code, dict):
            f.write(json.dumps(code, indent=2))
        else:
            f.write(str(code).strip())
        f.write("\n\n")


def clear_log_files() -> None:
    """Clear both trace and code log files."""
    open(TRACE_FILE, "w").close()
    open(CODE_FILE, "w").close()
