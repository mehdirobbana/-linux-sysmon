"""
Abstract base class and utilities for Linux metrics collectors.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BaseCollector(ABC):
    """Base class for all system metric collectors."""

    def __init__(self, proc_path: str = "/proc", sys_path: str = "/sys") -> None:
        self.proc_path = Path(proc_path)
        self.sys_path = Path(sys_path)

    @property
    def is_linux_proc_available(self) -> bool:
        """Check if target /proc filesystem exists and is accessible."""
        return self.proc_path.is_dir() and (self.proc_path / "stat").is_file()

    def read_proc_file(self, relative_path: str) -> str | None:
        """Safely read a file from the proc path, handling process churn and permissions."""
        target = self.proc_path / relative_path
        try:
            with open(target, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
            return None

    @abstractmethod
    def collect(self) -> dict[str, Any]:
        """Collect and return subsystem metrics."""
        raise NotImplementedError
