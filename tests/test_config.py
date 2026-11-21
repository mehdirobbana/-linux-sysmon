"""
Unit tests for AppConfig and 12-factor environment variable overrides.
"""

import os
import unittest

from linux_sysmon.config import AppConfig


class TestConfig(unittest.TestCase):
    def test_default_config(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.thresholds.cpu_warn_pct, 75.0)
        self.assertEqual(cfg.thresholds.cpu_crit_pct, 90.0)
        self.assertEqual(cfg.monitor.interval_seconds, 3.0)
        self.assertEqual(cfg.monitor.proc_path, "/proc")

    def test_env_var_overrides(self) -> None:
        os.environ["HOST_PROC"] = "/custom/host/proc"
        os.environ["SYSMON_CPU_WARN"] = "82.5"
        os.environ["SYSMON_INTERVAL"] = "1.5"

        try:
            cfg = AppConfig.load()
            self.assertEqual(cfg.monitor.proc_path, "/custom/host/proc")
            self.assertEqual(cfg.thresholds.cpu_warn_pct, 82.5)
            self.assertEqual(cfg.monitor.interval_seconds, 1.5)
        finally:
            del os.environ["HOST_PROC"]
            del os.environ["SYSMON_CPU_WARN"]
            del os.environ["SYSMON_INTERVAL"]


if __name__ == "__main__":
    unittest.main()
