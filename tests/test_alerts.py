"""
Unit tests for the Alert Engine and threshold breach evaluations.
"""

import unittest

from linux_sysmon.alerts.engine import AlertEngine, Severity
from linux_sysmon.config import AppConfig, Thresholds


class TestAlertEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.config = AppConfig()
        self.config.thresholds = Thresholds(
            cpu_warn_pct=70.0,
            cpu_crit_pct=85.0,
            mem_warn_pct=75.0,
            mem_crit_pct=90.0,
            disk_warn_pct=80.0,
            disk_crit_pct=90.0,
            load_warn_multiplier=1.5,
            load_crit_multiplier=2.5,
        )
        self.engine = AlertEngine(self.config)

    def test_healthy_snapshot(self) -> None:
        snapshot = {
            "timestamp": "2026-11-21 12:00:00",
            "cpu": {
                "usage_pct": 35.0,
                "core_count": 4,
                "load_averages": {"load_1m": 1.2},
            },
            "memory": {"used_pct": 50.0},
            "disk": {
                "filesystems": [
                    {"mount": "/", "used_pct": 60.0, "inodes_used_pct": 20.0}
                ]
            },
        }
        alerts = self.engine.evaluate(snapshot)
        self.assertEqual(len(alerts), 0)
        self.assertEqual(self.engine.get_overall_health(alerts), Severity.OK)

    def test_cpu_warning_and_critical(self) -> None:
        # Warning
        snap_warn = {
            "timestamp": "2026-11-21 12:00:00",
            "cpu": {
                "usage_pct": 74.0,
                "core_count": 4,
                "load_averages": {"load_1m": 1.0},
            },
            "memory": {"used_pct": 50.0},
            "disk": {"filesystems": []},
        }
        alerts_warn = self.engine.evaluate(snap_warn)
        self.assertEqual(len(alerts_warn), 1)
        self.assertEqual(alerts_warn[0].severity, Severity.WARNING)
        self.assertEqual(self.engine.get_overall_health(alerts_warn), Severity.WARNING)

        # Critical
        snap_crit = {
            "timestamp": "2026-11-21 12:00:00",
            "cpu": {
                "usage_pct": 92.0,
                "core_count": 4,
                "load_averages": {"load_1m": 1.0},
            },
            "memory": {"used_pct": 50.0},
            "disk": {"filesystems": []},
        }
        alerts_crit = self.engine.evaluate(snap_crit)
        self.assertEqual(len(alerts_crit), 1)
        self.assertEqual(alerts_crit[0].severity, Severity.CRITICAL)
        self.assertEqual(self.engine.get_overall_health(alerts_crit), Severity.CRITICAL)

    def test_memory_critical_and_oom_warning(self) -> None:
        snap = {
            "timestamp": "2026-11-21 12:00:00",
            "cpu": {
                "usage_pct": 20.0,
                "core_count": 2,
                "load_averages": {"load_1m": 0.5},
            },
            "memory": {"used_pct": 94.5},
            "disk": {"filesystems": []},
        }
        alerts = self.engine.evaluate(snap)
        self.assertTrue(
            any(
                a.subsystem == "memory" and a.severity == Severity.CRITICAL
                for a in alerts
            )
        )
        self.assertEqual(self.engine.get_overall_health(alerts), Severity.CRITICAL)

    def test_disk_inode_exhaustion_alert(self) -> None:
        snap = {
            "timestamp": "2026-11-21 12:00:00",
            "cpu": {
                "usage_pct": 10.0,
                "core_count": 2,
                "load_averages": {"load_1m": 0.2},
            },
            "memory": {"used_pct": 30.0},
            "disk": {
                "filesystems": [
                    {
                        "mount": "/var",
                        "used_pct": 40.0,
                        "inodes_used_pct": 95.0,
                    }  # Inodes full!
                ]
            },
        }
        alerts = self.engine.evaluate(snap)
        self.assertTrue(
            any(
                "Inodes" in a.metric and a.severity == Severity.CRITICAL for a in alerts
            )
        )


if __name__ == "__main__":
    unittest.main()
