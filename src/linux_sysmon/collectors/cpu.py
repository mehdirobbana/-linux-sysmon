"""
CPU Metrics Collector.
Directly parses Linux /proc/stat, /proc/loadavg, and /proc/cpuinfo.
Computes CPU utilization percentage using kernel jiffy deltas across sampling windows.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

from linux_sysmon.collectors.base import BaseCollector


@dataclass
class CpuJiffies:
    user: int = 0
    nice: int = 0
    system: int = 0
    idle: int = 0
    iowait: int = 0
    irq: int = 0
    softirq: int = 0
    steal: int = 0
    guest: int = 0
    guest_nice: int = 0
    timestamp: float = field(default_factory=time.time)

    @property
    def idle_time(self) -> int:
        return self.idle + self.iowait

    @property
    def busy_time(self) -> int:
        return (
            self.user + self.nice + self.system + self.irq + self.softirq + self.steal
        )

    @property
    def total_time(self) -> int:
        return self.idle_time + self.busy_time


class CpuCollector(BaseCollector):
    """Collects CPU utilization, per-core stats, and system load averages."""

    def __init__(self, proc_path: str = "/proc", sys_path: str = "/sys") -> None:
        super().__init__(proc_path, sys_path)
        self._prev_overall: CpuJiffies | None = None
        self._prev_cores: dict[str, CpuJiffies] = {}
        self._core_count: int = self._detect_core_count()

    def _detect_core_count(self) -> int:
        """Count CPU cores from /proc/cpuinfo or os.cpu_count()."""
        content = self.read_proc_file("cpuinfo")
        if content:
            processors = [
                line for line in content.splitlines() if line.startswith("processor")
            ]
            if processors:
                return len(processors)
        return os.cpu_count() or 1

    def _parse_stat_line(self, parts: list[str]) -> CpuJiffies:
        """Parse numerical fields from a /proc/stat cpu line."""
        nums = [int(p) for p in parts if p.isdigit()]
        # Linux /proc/stat can provide 4 to 10 columns depending on kernel version
        while len(nums) < 10:
            nums.append(0)
        return CpuJiffies(
            user=nums[0],
            nice=nums[1],
            system=nums[2],
            idle=nums[3],
            iowait=nums[4],
            irq=nums[5],
            softirq=nums[6],
            steal=nums[7],
            guest=nums[8],
            guest_nice=nums[9],
            timestamp=time.time(),
        )

    def _calc_usage(self, current: CpuJiffies, previous: CpuJiffies | None) -> float:
        """Calculate CPU usage percentage between two points in time."""
        if not previous:
            # First reading: compute instantaneous ratio since boot
            total = current.total_time
            if total == 0:
                return 0.0
            return round(100.0 * current.busy_time / total, 2)

        delta_total = current.total_time - previous.total_time
        delta_idle = current.idle_time - previous.idle_time

        if delta_total <= 0:
            return 0.0

        usage = 100.0 * (delta_total - delta_idle) / delta_total
        return round(max(0.0, min(100.0, usage)), 2)

    def _get_load_averages(self) -> dict[str, Any]:
        """Read 1m, 5m, 15m load averages from /proc/loadavg."""
        content = self.read_proc_file("loadavg")
        if content:
            parts = content.strip().split()
            if len(parts) >= 3:
                try:
                    load1 = float(parts[0])
                    load5 = float(parts[1])
                    load15 = float(parts[2])
                    procs = (
                        parts[3].split("/")
                        if len(parts) > 3 and "/" in parts[3]
                        else ["0", "0"]
                    )
                    return {
                        "load_1m": load1,
                        "load_5m": load5,
                        "load_15m": load15,
                        "running_processes": int(procs[0]),
                        "total_threads": int(procs[1]),
                    }
                except (ValueError, IndexError):
                    pass

        # Fallback / Non-Linux development simulation
        return {
            "load_1m": 0.55,
            "load_5m": 0.48,
            "load_15m": 0.42,
            "running_processes": 2,
            "total_threads": 128,
        }

    def collect(self) -> dict[str, Any]:
        """Collect current CPU metrics."""
        stat_content = self.read_proc_file("stat")

        if not stat_content:
            # Simulation / Fallback for non-Linux or testing
            return self._simulate_cpu_metrics()

        curr_overall: CpuJiffies | None = None
        curr_cores: dict[str, CpuJiffies] = {}

        for line in stat_content.splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "cpu":
                curr_overall = self._parse_stat_line(parts[1:])
            elif parts[0].startswith("cpu") and parts[0][3:].isdigit():
                core_name = parts[0]
                curr_cores[core_name] = self._parse_stat_line(parts[1:])

        if not curr_overall:
            return self._simulate_cpu_metrics()

        overall_usage = self._calc_usage(curr_overall, self._prev_overall)
        self._prev_overall = curr_overall

        per_core_usage: dict[str, float] = {}
        for core_name, core_jiffies in curr_cores.items():
            prev = self._prev_cores.get(core_name)
            per_core_usage[core_name] = self._calc_usage(core_jiffies, prev)
            self._prev_cores[core_name] = core_jiffies

        load = self._get_load_averages()

        # Breakdown of CPU time states
        breakdown = {
            "user_pct": round(
                100.0 * curr_overall.user / max(1, curr_overall.total_time), 2
            ),
            "system_pct": round(
                100.0 * curr_overall.system / max(1, curr_overall.total_time), 2
            ),
            "idle_pct": round(
                100.0 * curr_overall.idle / max(1, curr_overall.total_time), 2
            ),
            "iowait_pct": round(
                100.0 * curr_overall.iowait / max(1, curr_overall.total_time), 2
            ),
            "steal_pct": round(
                100.0 * curr_overall.steal / max(1, curr_overall.total_time), 2
            ),
        }

        return {
            "usage_pct": overall_usage,
            "core_count": self._core_count,
            "per_core": per_core_usage,
            "breakdown": breakdown,
            "load_averages": load,
        }

    def _simulate_cpu_metrics(self) -> dict[str, Any]:
        """Simulation metrics for cross-platform dev/demo testing."""
        return {
            "usage_pct": 24.5,
            "core_count": self._core_count,
            "per_core": {
                f"cpu{i}": round(20.0 + (i * 3.5) % 30, 2)
                for i in range(self._core_count)
            },
            "breakdown": {
                "user_pct": 14.2,
                "system_pct": 8.1,
                "idle_pct": 75.5,
                "iowait_pct": 1.8,
                "steal_pct": 0.4,
            },
            "load_averages": self._get_load_averages(),
        }
