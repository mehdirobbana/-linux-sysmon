"""
Terminal Reporter.
Renders an interactive, color-coded CLI dashboard using Rich (with ANSI fallback).
Displays system overview, CPU, Memory, Disks, Network, Top Processes, and Active Alerts.
"""

from __future__ import annotations

from typing import Any

from linux_sysmon.alerts.engine import Alert, Severity

try:
    from rich import box
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    HAS_RICH = True
except ImportError:
    HAS_RICH = False


class TerminalReporter:
    """Renders formatted CLI dashboard views of system health."""

    def __init__(self) -> None:
        self.console = Console() if HAS_RICH else None

    def render_snapshot(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
    ) -> None:
        """Render complete formatted dashboard to stdout."""
        if HAS_RICH and self.console:
            self._render_rich(snapshot, alerts, overall_health)
        else:
            self._render_ansi(snapshot, alerts, overall_health)

    def _render_rich(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
    ) -> None:
        """Render using Rich library components."""
        console = self.console
        assert console is not None

        # Health status badge
        health_styles = {
            Severity.OK: ("[bold green]● HEALTHY (OK)[/bold green]", "green"),
            Severity.WARNING: (
                "[bold yellow]▲ WARNING DETECTED[/bold yellow]",
                "yellow",
            ),
            Severity.CRITICAL: (
                "[bold red]✖ CRITICAL ATTENTION REQUIRED[/bold red]",
                "red",
            ),
        }
        badge, border_color = health_styles.get(
            overall_health, ("[white]UNKNOWN[/white]", "white")
        )

        host = snapshot["host"]
        header_text = (
            f"[bold cyan]Linux System Monitor[/bold cyan] v1.0.0  |  "
            f"Host: [bold white]{host['hostname']}[/bold white] ({host['distro']})  |  "
            f"Kernel: {host['kernel']}  |  "
            f"Uptime: {host['uptime']}  |  "
            f"Status: {badge}"
        )
        console.print(Panel(header_text, border_style=border_color, box=box.ROUNDED))

        # Core Resource Cards (CPU & Memory Table)
        res_table = Table(box=box.SIMPLE_HEAD, expand=True)
        res_table.add_column("Subsystem", style="bold cyan")
        res_table.add_column("Utilization", justify="center")
        res_table.add_column("Breakdown / Details", justify="left")
        res_table.add_column("Load / Swap", justify="left")

        # CPU row
        cpu = snapshot["cpu"]
        cpu_usage = cpu.get("usage_pct", 0.0)
        cpu_color = (
            "red" if cpu_usage >= 90 else ("yellow" if cpu_usage >= 75 else "green")
        )
        cpu_bar = self._make_progress_bar(cpu_usage)
        load = cpu.get("load_averages", {})
        load_str = f"1m: {load.get('load_1m', 0):.2f} | 5m: {load.get('load_5m', 0):.2f} | 15m: {load.get('load_15m', 0):.2f}"
        cpu_details = f"{cpu.get('core_count', 1)} Cores | usr: {cpu.get('breakdown', {}).get('user_pct', 0)}% sys: {cpu.get('breakdown', {}).get('system_pct', 0)}% iowait: {cpu.get('breakdown', {}).get('iowait_pct', 0)}%"

        res_table.add_row(
            "CPU",
            f"[{cpu_color}]{cpu_bar} {cpu_usage:.1f}%[/{cpu_color}]",
            cpu_details,
            load_str,
        )

        # Memory row
        mem = snapshot["memory"]
        mem_usage = mem.get("used_pct", 0.0)
        mem_color = (
            "red" if mem_usage >= 90 else ("yellow" if mem_usage >= 80 else "green")
        )
        mem_bar = self._make_progress_bar(mem_usage)
        mem_details = f"Used: {mem.get('used_human', '')} / {mem.get('total_human', '')} (Avail: {mem.get('available_human', '')})"
        swap = mem.get("swap", {})
        swap_str = f"Swap: {swap.get('used_human', '')} / {swap.get('total_human', '')} ({swap.get('used_pct', 0):.1f}%)"

        res_table.add_row(
            "Memory (RAM)",
            f"[{mem_color}]{mem_bar} {mem_usage:.1f}%[/{mem_color}]",
            mem_details,
            swap_str,
        )

        console.print(res_table)

        # Disks Table
        disk = snapshot["disk"]
        disk_table = Table(
            title="Storage Filesystems & Inodes", box=box.ROUNDED, expand=True
        )
        disk_table.add_column("Mount", style="bold yellow")
        disk_table.add_column("Used / Total Space", justify="left")
        disk_table.add_column("Space Utilization", justify="center")
        disk_table.add_column("Inodes Used", justify="left")

        for fs in disk.get("filesystems", []):
            d_pct = fs.get("used_pct", 0.0)
            d_color = "red" if d_pct >= 90 else ("yellow" if d_pct >= 80 else "green")
            d_bar = self._make_progress_bar(d_pct)
            ino_pct = fs.get("inodes_used_pct", 0.0)
            disk_table.add_row(
                fs.get("mount", "/"),
                f"{fs.get('used_human', '')} / {fs.get('total_human', '')}",
                f"[{d_color}]{d_bar} {d_pct:.1f}%[/{d_color}]",
                f"{fs.get('inodes_used', 0):,} ({ino_pct:.1f}%)",
            )
        console.print(disk_table)

        # Network Throughput Summary
        net = snapshot["network"]
        net_text = (
            f"[bold green]Network I/O:[/bold green]  "
            f"RX: [bold]{net.get('total_rx_kb_s', 0):.1f} KB/s[/bold]  |  "
            f"TX: [bold]{net.get('total_tx_kb_s', 0):.1f} KB/s[/bold]"
        )
        console.print(Panel(net_text, box=box.SIMPLE))

        # Top Processes Table
        procs = snapshot.get("processes", {})
        proc_table = Table(
            title=f"Top Processes by Resident Memory (Total: {procs.get('total_count', 0)})",
            box=box.ROUNDED,
            expand=True,
        )
        proc_table.add_column("PID", style="dim", justify="right")
        proc_table.add_column("Name", style="bold cyan")
        proc_table.add_column("User", style="magenta")
        proc_table.add_column("State", justify="center")
        proc_table.add_column("RSS Memory", justify="right", style="green")
        proc_table.add_column("Command Line", style="dim white")

        for p in procs.get("top_memory", []):
            proc_table.add_row(
                str(p.get("pid")),
                p.get("name", ""),
                p.get("user", ""),
                p.get("state", ""),
                p.get("rss_human", ""),
                p.get("cmdline", ""),
            )
        console.print(proc_table)

        # Active Alerts Section
        if alerts:
            alert_table = Table(
                title="⚠️ Active System Alerts",
                box=box.HEAVY,
                border_style="red" if overall_health == Severity.CRITICAL else "yellow",
                expand=True,
            )
            alert_table.add_column("Severity", justify="center")
            alert_table.add_column("Metric", style="bold")
            alert_table.add_column("Message")
            alert_table.add_column("DevOps Remediation", style="italic")

            for a in alerts:
                sev_color = "red" if a.severity == Severity.CRITICAL else "yellow"
                alert_table.add_row(
                    f"[{sev_color} bold]{a.severity.value}[/{sev_color} bold]",
                    a.metric,
                    a.message,
                    a.recommendation,
                )
            console.print(alert_table)
        else:
            console.print(
                "[bold green]✔ All systems operational. Zero threshold violations detected.[/bold green]\n"
            )

    def _render_ansi(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
    ) -> None:
        """Clean ANSI / ASCII fallback if Rich is not installed."""
        host = snapshot["host"]
        print("=" * 80)
        print(
            f"LINUX SYSTEM MONITOR v1.0.0 | Host: {host['hostname']} | OS: {host['os']}"
        )
        print(f"Uptime: {host['uptime']} | Status: {overall_health.value}")
        print("=" * 80)

        cpu = snapshot["cpu"]
        mem = snapshot["memory"]
        print(
            f"CPU Usage:    {cpu.get('usage_pct', 0):.1f}% (Cores: {cpu.get('core_count', 1)})"
        )
        print(
            f"Memory (RAM): {mem.get('used_pct', 0):.1f}% ({mem.get('used_human', '')} / {mem.get('total_human', '')})"
        )

        print("\nFilesystems:")
        for fs in snapshot["disk"].get("filesystems", []):
            print(
                f"  {fs.get('mount', '/')}: {fs.get('used_pct', 0):.1f}% used ({fs.get('used_human', '')} / {fs.get('total_human', '')})"
            )

        print("\nTop Processes:")
        for p in snapshot.get("processes", {}).get("top_memory", [])[:5]:
            print(
                f"  PID {p['pid']} [{p['name']}] RSS: {p['rss_human']} User: {p['user']}"
            )

        if alerts:
            print("\nACTIVE ALERTS:")
            for a in alerts:
                print(f"  [{a.severity.value}] {a.metric}: {a.message}")
                print(f"    Recommendation: {a.recommendation}")
        else:
            print("\n[OK] No active alerts.")
        print("=" * 80)

    @staticmethod
    def _make_progress_bar(pct: float, width: int = 20) -> str:
        filled = int((pct / 100.0) * width)
        filled = max(0, min(width, filled))
        bar = "█" * filled + "░" * (width - filled)
        return bar
