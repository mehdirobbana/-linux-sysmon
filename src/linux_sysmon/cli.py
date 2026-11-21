"""
CLI Entry Point for linux-sysmon.
Supports one-off snapshots, continuous monitoring, health-check probes, and HTML reports.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from linux_sysmon.alerts.engine import AlertEngine, Severity
from linux_sysmon.alerts.notifier import AlertNotifier
from linux_sysmon.collectors.factory import SystemMetricsManager
from linux_sysmon.config import AppConfig
from linux_sysmon.reporters.html_reporter import HtmlReporter
from linux_sysmon.reporters.json_reporter import JsonReporter
from linux_sysmon.reporters.terminal import TerminalReporter


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="linux-sysmon",
        description="Production-grade Linux System Resource Monitor & Alerting Engine",
    )
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="Path to YAML configuration file",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Command: snapshot (default)
    snap_p = subparsers.add_parser(
        "snapshot", help="Capture a single system health snapshot"
    )
    snap_p.add_argument(
        "--format",
        "-f",
        choices=["table", "json", "html"],
        default="table",
        help="Output presentation format (default: table)",
    )
    snap_p.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="File path to save the generated report/data",
    )

    # Command: monitor (continuous)
    mon_p = subparsers.add_parser(
        "monitor", help="Continuously monitor resources with live refresh"
    )
    mon_p.add_argument(
        "--interval",
        "-i",
        type=float,
        default=None,
        help="Refresh interval in seconds (default from config: 3.0)",
    )
    mon_p.add_argument(
        "--stream-json",
        action="store_true",
        help="Stream Newline-Delimited JSON (NDJSON) telemetry instead of terminal UI",
    )

    # Command: check (probe / healthcheck)
    subparsers.add_parser(
        "check",
        help="Run healthcheck probe (exits 0=OK, 1=WARNING, 2=CRITICAL) for Docker/K8s/monitoring",
    )

    # Command: report (generate standalone HTML report)
    rep_p = subparsers.add_parser(
        "report", help="Generate standalone executive HTML health report"
    )
    rep_p.add_argument(
        "--output",
        "-o",
        type=str,
        default="sysmon_report.html",
        help="Path to output HTML report file (default: sysmon_report.html)",
    )

    return parser.parse_args(argv)


def run_snapshot(
    config: AppConfig,
    manager: SystemMetricsManager,
    fmt: str = "table",
    output_path: str | None = None,
) -> int:
    """Capture single telemetry snapshot, evaluate alerts, and display/save."""
    # Warm up CPU delta calculation
    manager.collect()
    time.sleep(0.5)

    snapshot = manager.collect()
    engine = AlertEngine(config)
    alerts = engine.evaluate(snapshot)
    overall_health = engine.get_overall_health(alerts)

    # Dispatch alerts if notifier configured
    notifier = AlertNotifier(config)
    notifier.dispatch(alerts)

    if fmt == "table":
        TerminalReporter().render_snapshot(snapshot, alerts, overall_health)
    elif fmt == "json":
        json_out = JsonReporter().format_payload(snapshot, alerts, overall_health)
        if output_path:
            Path(output_path).write_text(json_out, encoding="utf-8")
            print(f"[linux-sysmon] JSON telemetry saved to {output_path}")
        else:
            print(json_out)
    elif fmt == "html":
        out_file = output_path or "sysmon_report.html"
        saved = HtmlReporter().generate(snapshot, alerts, overall_health, out_file)
        print(f"[linux-sysmon] HTML Health Report generated: {saved}")

    return (
        2
        if overall_health == Severity.CRITICAL
        else (1 if overall_health == Severity.WARNING else 0)
    )


def run_monitor(
    config: AppConfig,
    manager: SystemMetricsManager,
    interval: float,
    stream_json: bool = False,
) -> None:
    """Continuously loop and monitor."""
    engine = AlertEngine(config)
    notifier = AlertNotifier(config)
    terminal = TerminalReporter()
    json_reporter = JsonReporter()

    if not stream_json:
        print(
            f"[linux-sysmon] Starting real-time monitor (interval: {interval}s). Press Ctrl+C to exit...\n"
        )

    try:
        while True:
            snapshot = manager.collect()
            alerts = engine.evaluate(snapshot)
            overall_health = engine.get_overall_health(alerts)

            notifier.dispatch(alerts)

            if stream_json:
                print(
                    json_reporter.format_ndjson(snapshot, alerts, overall_health),
                    flush=True,
                )
            else:
                # Clear terminal screen between frames
                print("\033[H\033[J", end="")
                terminal.render_snapshot(snapshot, alerts, overall_health)

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[linux-sysmon] Monitor stopped by user.")


def run_check(config: AppConfig, manager: SystemMetricsManager) -> int:
    """Execute threshold check and exit with Linux status code (0=OK, 1=WARN, 2=CRIT)."""
    manager.collect()
    time.sleep(0.5)
    snapshot = manager.collect()
    engine = AlertEngine(config)
    alerts = engine.evaluate(snapshot)
    overall_health = engine.get_overall_health(alerts)

    if overall_health == Severity.CRITICAL:
        print(f"CRITICAL: {len(alerts)} threshold breach(es) detected.")
        for a in alerts:
            print(f"  - [{a.severity.value}] {a.metric}: {a.message}")
        return 2
    elif overall_health == Severity.WARNING:
        print(f"WARNING: {len(alerts)} warning threshold breach(es) detected.")
        for a in alerts:
            print(f"  - [{a.severity.value}] {a.metric}: {a.message}")
        return 1
    else:
        print("OK: All system metrics within healthy parameters.")
        return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    config = AppConfig.load(args.config)
    manager = SystemMetricsManager(config)

    cmd = args.command or "snapshot"

    if cmd == "snapshot":
        fmt = getattr(args, "format", "table")
        out = getattr(args, "output", None)
        return run_snapshot(config, manager, fmt=fmt, output_path=out)
    elif cmd == "monitor":
        interval = args.interval or config.monitor.interval_seconds
        run_monitor(config, manager, interval=interval, stream_json=args.stream_json)
        return 0
    elif cmd == "check":
        return run_check(config, manager)
    elif cmd == "report":
        return run_snapshot(config, manager, fmt="html", output_path=args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
