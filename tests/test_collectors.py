"""
Unit tests for Linux System Monitor metric collectors.
Uses mocked /proc filesystem fixtures to verify parsing logic on any platform.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from linux_sysmon.collectors.cpu import CpuCollector, CpuJiffies
from linux_sysmon.collectors.memory import MemoryCollector
from linux_sysmon.collectors.network import NetworkCollector


class TestCollectors(unittest.TestCase):
    def setUp(self) -> None:
        self.test_dir = tempfile.mkdtemp()
        self.mock_proc = Path(self.test_dir) / "proc"
        self.mock_proc.mkdir(parents=True)
        (self.mock_proc / "net").mkdir(parents=True)

        fixtures_dir = Path(__file__).parent / "fixtures"

        # Copy fixtures into mock proc
        shutil.copy(fixtures_dir / "proc_stat.txt", self.mock_proc / "stat")
        shutil.copy(fixtures_dir / "proc_meminfo.txt", self.mock_proc / "meminfo")
        shutil.copy(fixtures_dir / "proc_loadavg.txt", self.mock_proc / "loadavg")
        shutil.copy(fixtures_dir / "proc_net_dev.txt", self.mock_proc / "net" / "dev")

    def tearDown(self) -> None:
        shutil.rmtree(self.test_dir)

    def test_cpu_collector_parsing(self) -> None:
        collector = CpuCollector(proc_path=str(self.mock_proc))
        metrics = collector.collect()

        self.assertIn("usage_pct", metrics)
        self.assertIn("per_core", metrics)
        self.assertIn("load_averages", metrics)
        self.assertEqual(metrics["load_averages"]["load_1m"], 1.85)
        self.assertEqual(metrics["load_averages"]["load_5m"], 2.10)
        self.assertEqual(metrics["load_averages"]["load_15m"], 1.95)
        self.assertEqual(metrics["load_averages"]["running_processes"], 3)
        self.assertEqual(metrics["load_averages"]["total_threads"], 420)

    def test_cpu_jiffies_delta_calculation(self) -> None:
        collector = CpuCollector(proc_path=str(self.mock_proc))
        j1 = CpuJiffies(user=100, nice=0, system=50, idle=800, iowait=50, timestamp=1.0)
        j2 = CpuJiffies(
            user=200, nice=0, system=100, idle=1500, iowait=100, timestamp=2.0
        )

        # delta active = (100 - 0) + (50) = 150
        # delta idle = (700) + (50) = 750
        # delta total = 900
        # usage = 150 / 900 * 100 = 16.67%
        usage = collector._calc_usage(j2, j1)
        self.assertAlmostEqual(usage, 16.67, places=1)

    def test_memory_collector_available_calculation(self) -> None:
        collector = MemoryCollector(proc_path=str(self.mock_proc))
        metrics = collector.collect()

        # MemTotal: 16301248 kB = 16692477952 bytes
        # MemAvailable: 9812400 kB = 10047897600 bytes
        # Used = 16301248 - 9812400 = 6488848 kB = 6644580352 bytes (~39.8%)
        self.assertEqual(metrics["total_bytes"], 16301248 * 1024)
        self.assertEqual(metrics["available_bytes"], 9812400 * 1024)
        self.assertAlmostEqual(metrics["used_pct"], 39.81, places=1)
        self.assertIn("GiB", metrics["total_human"])
        self.assertIn("GiB", metrics["available_human"])
        self.assertIn("swap", metrics)

    def test_network_collector_interface_parsing(self) -> None:
        collector = NetworkCollector(proc_path=str(self.mock_proc))
        metrics = collector.collect()

        self.assertIn("interfaces", metrics)
        self.assertIn("eth0", metrics["interfaces"])
        self.assertIn("lo", metrics["interfaces"])
        eth0 = metrics["interfaces"]["eth0"]
        self.assertEqual(eth0["rx_errors"], 0)
        self.assertEqual(eth0["tx_errors"], 0)


if __name__ == "__main__":
    unittest.main()
