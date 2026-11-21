"""
Configuration management for linux-sysmon.
Follows 12-Factor App principles: defaults -> config file -> environment variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml  # type: ignore

    HAS_YAML = True
except ImportError:
    HAS_YAML = False


@dataclass
class Thresholds:
    cpu_warn_pct: float = 75.0
    cpu_crit_pct: float = 90.0
    mem_warn_pct: float = 80.0
    mem_crit_pct: float = 90.0
    disk_warn_pct: float = 80.0
    disk_crit_pct: float = 90.0
    # Alert if 1-min load average exceeds CPU core count * multiplier
    load_warn_multiplier: float = 1.5
    load_crit_multiplier: float = 3.0


@dataclass
class AlertConfig:
    enabled: bool = True
    log_file: str | None = "alerts.log"
    webhook_url: str | None = None
    min_severity: str = "WARNING"  # INFO, WARNING, CRITICAL


@dataclass
class MonitorConfig:
    interval_seconds: float = 3.0
    top_processes_count: int = 5
    disk_mounts: list[str] = field(default_factory=lambda: ["/"])
    proc_path: str = "/proc"
    sys_path: str = "/sys"


@dataclass
class AppConfig:
    thresholds: Thresholds = field(default_factory=Thresholds)
    alerts: AlertConfig = field(default_factory=AlertConfig)
    monitor: MonitorConfig = field(default_factory=MonitorConfig)

    @classmethod
    def load(cls, config_path: str | Path | None = None) -> AppConfig:
        """Load configuration hierarchy: Defaults -> Config File -> Environment Variables."""
        config = cls()

        # 1. Load from file if specified or default exists
        file_to_load = None
        if config_path:
            file_to_load = Path(config_path)
        elif Path("config.yaml").is_file():
            file_to_load = Path("config.yaml")
        elif Path("/etc/linux-sysmon/config.yaml").is_file():
            file_to_load = Path("/etc/linux-sysmon/config.yaml")

        if file_to_load and file_to_load.is_file():
            config._merge_file(file_to_load)

        # 2. Environment variable overrides (12-Factor app)
        config._apply_env_overrides()

        return config

    def _merge_file(self, path: Path) -> None:
        """Merge values from a YAML configuration file."""
        if not HAS_YAML:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data: dict[str, Any] = yaml.safe_load(f) or {}

            if "thresholds" in data and isinstance(data["thresholds"], dict):
                t = data["thresholds"]
                self.thresholds.cpu_warn_pct = float(
                    t.get("cpu_warn_pct", self.thresholds.cpu_warn_pct)
                )
                self.thresholds.cpu_crit_pct = float(
                    t.get("cpu_crit_pct", self.thresholds.cpu_crit_pct)
                )
                self.thresholds.mem_warn_pct = float(
                    t.get("mem_warn_pct", self.thresholds.mem_warn_pct)
                )
                self.thresholds.mem_crit_pct = float(
                    t.get("mem_crit_pct", self.thresholds.mem_crit_pct)
                )
                self.thresholds.disk_warn_pct = float(
                    t.get("disk_warn_pct", self.thresholds.disk_warn_pct)
                )
                self.thresholds.disk_crit_pct = float(
                    t.get("disk_crit_pct", self.thresholds.disk_crit_pct)
                )
                self.thresholds.load_warn_multiplier = float(
                    t.get("load_warn_multiplier", self.thresholds.load_warn_multiplier)
                )
                self.thresholds.load_crit_multiplier = float(
                    t.get("load_crit_multiplier", self.thresholds.load_crit_multiplier)
                )

            if "alerts" in data and isinstance(data["alerts"], dict):
                a = data["alerts"]
                self.alerts.enabled = bool(a.get("enabled", self.alerts.enabled))
                self.alerts.log_file = a.get("log_file", self.alerts.log_file)
                self.alerts.webhook_url = a.get("webhook_url", self.alerts.webhook_url)
                self.alerts.min_severity = str(
                    a.get("min_severity", self.alerts.min_severity)
                ).upper()

            if "monitor" in data and isinstance(data["monitor"], dict):
                m = data["monitor"]
                self.monitor.interval_seconds = float(
                    m.get("interval_seconds", self.monitor.interval_seconds)
                )
                self.monitor.top_processes_count = int(
                    m.get("top_processes_count", self.monitor.top_processes_count)
                )
                if "disk_mounts" in m and isinstance(m["disk_mounts"], list):
                    self.monitor.disk_mounts = [str(x) for x in m["disk_mounts"]]
                self.monitor.proc_path = str(m.get("proc_path", self.monitor.proc_path))
                self.monitor.sys_path = str(m.get("sys_path", self.monitor.sys_path))

        except (OSError, ValueError, KeyError):
            # Fall back gracefully to defaults if config file is invalid or corrupt
            pass

    def _apply_env_overrides(self) -> None:
        """Allow any setting to be overridden via SYSMON_* or HOST_PROC env vars."""
        # HOST_PROC is standard in containerized agents (Node Exporter, Datadog)
        if "HOST_PROC" in os.environ:
            self.monitor.proc_path = os.environ["HOST_PROC"]
        if "HOST_SYS" in os.environ:
            self.monitor.sys_path = os.environ["HOST_SYS"]

        if "SYSMON_INTERVAL" in os.environ:
            self.monitor.interval_seconds = float(os.environ["SYSMON_INTERVAL"])
        if "SYSMON_TOP_PROCESSES" in os.environ:
            self.monitor.top_processes_count = int(os.environ["SYSMON_TOP_PROCESSES"])

        if "SYSMON_CPU_WARN" in os.environ:
            self.thresholds.cpu_warn_pct = float(os.environ["SYSMON_CPU_WARN"])
        if "SYSMON_CPU_CRIT" in os.environ:
            self.thresholds.cpu_crit_pct = float(os.environ["SYSMON_CPU_CRIT"])
        if "SYSMON_MEM_WARN" in os.environ:
            self.thresholds.mem_warn_pct = float(os.environ["SYSMON_MEM_WARN"])
        if "SYSMON_MEM_CRIT" in os.environ:
            self.thresholds.mem_crit_pct = float(os.environ["SYSMON_MEM_CRIT"])
        if "SYSMON_DISK_WARN" in os.environ:
            self.thresholds.disk_warn_pct = float(os.environ["SYSMON_DISK_WARN"])
        if "SYSMON_DISK_CRIT" in os.environ:
            self.thresholds.disk_crit_pct = float(os.environ["SYSMON_DISK_CRIT"])

        if "SYSMON_ALERT_WEBHOOK" in os.environ:
            self.alerts.webhook_url = os.environ["SYSMON_ALERT_WEBHOOK"]
        if "SYSMON_ALERT_LOG" in os.environ:
            self.alerts.log_file = os.environ["SYSMON_ALERT_LOG"]
