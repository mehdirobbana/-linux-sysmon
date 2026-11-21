"""
Alert Engine.
Evaluates system snapshot telemetry against configured operational thresholds.
Produces structured alerts with remediation recommendations.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from typing import Any

from linux_sysmon.config import AppConfig


class Severity(str, Enum):
    OK = "OK"
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class Alert:
    timestamp: str
    subsystem: str
    severity: Severity
    metric: str
    current_value: float
    threshold_value: float
    message: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "subsystem": self.subsystem,
            "severity": self.severity.value,
            "metric": self.metric,
            "current_value": self.current_value,
            "threshold_value": self.threshold_value,
            "message": self.message,
            "recommendation": self.recommendation,
        }


class AlertEngine:
    """Evaluates telemetry snapshots and determines threshold breach states."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def evaluate(self, snapshot: dict[str, Any]) -> list[Alert]:
        """Evaluate a snapshot and return active alerts."""
        alerts: list[Alert] = []
        t = self.config.thresholds
        now = snapshot.get("timestamp", time.strftime("%Y-%m-%d %H:%M:%S"))

        # 1. CPU Usage Check
        cpu = snapshot.get("cpu", {})
        cpu_usage = cpu.get("usage_pct", 0.0)
        if cpu_usage >= t.cpu_crit_pct:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="cpu",
                    severity=Severity.CRITICAL,
                    metric="CPU Utilization",
                    current_value=cpu_usage,
                    threshold_value=t.cpu_crit_pct,
                    message=f"CPU usage is critical at {cpu_usage:.1f}% (threshold {t.cpu_crit_pct:.1f}%)",
                    recommendation="Inspect top active processes immediately. Check for infinite loops or scale compute nodes.",
                )
            )
        elif cpu_usage >= t.cpu_warn_pct:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="cpu",
                    severity=Severity.WARNING,
                    metric="CPU Utilization",
                    current_value=cpu_usage,
                    threshold_value=t.cpu_warn_pct,
                    message=f"CPU usage is high at {cpu_usage:.1f}% (threshold {t.cpu_warn_pct:.1f}%)",
                    recommendation="Monitor CPU trend. Consider autoscaling or checking CPU affinity.",
                )
            )

        # 2. Load Average Check
        core_count = max(1, cpu.get("core_count", 1))
        load_info = cpu.get("load_averages", {})
        load_1m = load_info.get("load_1m", 0.0)
        crit_load = round(core_count * t.load_crit_multiplier, 2)
        warn_load = round(core_count * t.load_warn_multiplier, 2)

        if load_1m >= crit_load:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="load",
                    severity=Severity.CRITICAL,
                    metric="System Load (1m)",
                    current_value=load_1m,
                    threshold_value=crit_load,
                    message=f"Load average ({load_1m:.2f}) critically exceeds capacity for {core_count} cores (limit {crit_load:.2f})",
                    recommendation="Processes are queuing for CPU or blocked in I/O wait (D state). Check disk I/O and process queue.",
                )
            )
        elif load_1m >= warn_load:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="load",
                    severity=Severity.WARNING,
                    metric="System Load (1m)",
                    current_value=load_1m,
                    threshold_value=warn_load,
                    message=f"Load average ({load_1m:.2f}) is elevated above normal core capacity (threshold {warn_load:.2f})",
                    recommendation="Monitor thread queue and system throughput.",
                )
            )

        # 3. Memory Check
        mem = snapshot.get("memory", {})
        mem_pct = mem.get("used_pct", 0.0)
        if mem_pct >= t.mem_crit_pct:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="memory",
                    severity=Severity.CRITICAL,
                    metric="Memory Utilization",
                    current_value=mem_pct,
                    threshold_value=t.mem_crit_pct,
                    message=f"RAM usage is critical at {mem_pct:.1f}% (threshold {t.mem_crit_pct:.1f}%). Risk of OOM killer invocation!",
                    recommendation="Check top memory consumers with top/ps. Free cache or restart leaking services before kernel OOM kill.",
                )
            )
        elif mem_pct >= t.mem_warn_pct:
            alerts.append(
                Alert(
                    timestamp=now,
                    subsystem="memory",
                    severity=Severity.WARNING,
                    metric="Memory Utilization",
                    current_value=mem_pct,
                    threshold_value=t.mem_warn_pct,
                    message=f"RAM usage is high at {mem_pct:.1f}% (threshold {t.mem_warn_pct:.1f}%)",
                    recommendation="Track memory allocation trend and check swap utilization.",
                )
            )

        # 4. Disk Storage & Inodes Check
        disk = snapshot.get("disk", {})
        for fs in disk.get("filesystems", []):
            mount = fs.get("mount", "/")
            used_pct = fs.get("used_pct", 0.0)
            if used_pct >= t.disk_crit_pct:
                alerts.append(
                    Alert(
                        timestamp=now,
                        subsystem="disk",
                        severity=Severity.CRITICAL,
                        metric=f"Disk Space ({mount})",
                        current_value=used_pct,
                        threshold_value=t.disk_crit_pct,
                        message=f"Filesystem '{mount}' is at {used_pct:.1f}% capacity (threshold {t.disk_crit_pct:.1f}%)",
                        recommendation="Clean rotated logs, remove temporary files, or expand volume capacity immediately.",
                    )
                )
            elif used_pct >= t.disk_warn_pct:
                alerts.append(
                    Alert(
                        timestamp=now,
                        subsystem="disk",
                        severity=Severity.WARNING,
                        metric=f"Disk Space ({mount})",
                        current_value=used_pct,
                        threshold_value=t.disk_warn_pct,
                        message=f"Filesystem '{mount}' capacity warning: {used_pct:.1f}% (threshold {t.disk_warn_pct:.1f}%)",
                        recommendation="Schedule disk cleanup or log archiving.",
                    )
                )

            # Inode exhaustion check (classic Linux outage trigger!)
            inodes_pct = fs.get("inodes_used_pct", 0.0)
            if inodes_pct >= t.disk_crit_pct:
                alerts.append(
                    Alert(
                        timestamp=now,
                        subsystem="disk",
                        severity=Severity.CRITICAL,
                        metric=f"Disk Inodes ({mount})",
                        current_value=inodes_pct,
                        threshold_value=t.disk_crit_pct,
                        message=f"Filesystem '{mount}' inode exhaustion: {inodes_pct:.1f}% used",
                        recommendation="Find and remove directories with millions of small files (e.g., session files, cache).",
                    )
                )

        return alerts

    def get_overall_health(self, alerts: list[Alert]) -> Severity:
        """Determine overall system health grade."""
        if any(a.severity == Severity.CRITICAL for a in alerts):
            return Severity.CRITICAL
        if any(a.severity == Severity.WARNING for a in alerts):
            return Severity.WARNING
        return Severity.OK
