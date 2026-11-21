"""
HTML Executive Health Reporter.
Generates a standalone, responsive, modern HTML dashboard report.
Requires no external web server or CDN dependencies.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from linux_sysmon.alerts.engine import Alert, Severity


class HtmlReporter:
    """Generates standalone HTML system inspection reports."""

    def generate(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
        output_path: str = "sysmon_report.html",
    ) -> Path:
        """Render snapshot and alerts into an HTML file."""
        html_content = self._render_template(snapshot, alerts, overall_health)
        dest = Path(output_path)
        dest.write_text(html_content, encoding="utf-8")
        return dest.resolve()

    def _render_template(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
    ) -> str:
        host = snapshot["host"]
        cpu = snapshot["cpu"]
        mem = snapshot["memory"]
        disk = snapshot["disk"]
        net = snapshot["network"]
        procs = snapshot.get("processes", {})

        # Status badge colors
        badge_class = {
            Severity.OK: "status-ok",
            Severity.WARNING: "status-warn",
            Severity.CRITICAL: "status-crit",
        }.get(overall_health, "status-ok")

        # HTML generation
        rows_fs = ""
        for fs in disk.get("filesystems", []):
            pct = fs.get("used_pct", 0)
            color_class = (
                "bar-crit" if pct >= 90 else ("bar-warn" if pct >= 80 else "bar-ok")
            )
            rows_fs += f"""
            <tr>
                <td><strong>{fs.get("mount", "/")}</strong></td>
                <td>{fs.get("used_human", "")} / {fs.get("total_human", "")}</td>
                <td>
                    <div class="progress-bg"><div class="progress-bar {color_class}" style="width: {pct}%;"></div></div>
                    <span class="pct-text">{pct:.1f}%</span>
                </td>
                <td>{fs.get("inodes_used", 0):,} ({fs.get("inodes_used_pct", 0):.1f}%)</td>
            </tr>
            """

        rows_procs = ""
        for p in procs.get("top_memory", []):
            rows_procs += f"""
            <tr>
                <td>{p.get("pid")}</td>
                <td><strong>{p.get("name")}</strong></td>
                <td>{p.get("user")}</td>
                <td><span class="state-pill">{p.get("state")}</span></td>
                <td><code>{p.get("rss_human")}</code></td>
                <td class="cmd-cell">{p.get("cmdline")}</td>
            </tr>
            """

        rows_alerts = ""
        if alerts:
            for a in alerts:
                sev_cls = (
                    "alert-crit" if a.severity == Severity.CRITICAL else "alert-warn"
                )
                rows_alerts += f"""
                <tr class="{sev_cls}">
                    <td><strong>{a.severity.value}</strong></td>
                    <td>{a.metric}</td>
                    <td>{a.message}</td>
                    <td><em>{a.recommendation}</em></td>
                </tr>
                """
        else:
            rows_alerts = """
            <tr>
                <td colspan="4" class="no-alerts">✔ No active alerts. All metric thresholds are within safe operating boundaries.</td>
            </tr>
            """

        cpu_usage = cpu.get("usage_pct", 0)
        mem_usage = mem.get("used_pct", 0)
        cpu_bar_class = (
            "bar-crit"
            if cpu_usage >= 90
            else ("bar-warn" if cpu_usage >= 75 else "bar-ok")
        )
        mem_bar_class = (
            "bar-crit"
            if mem_usage >= 90
            else ("bar-warn" if mem_usage >= 80 else "bar-ok")
        )

        load = cpu.get("load_averages", {})

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Linux System Health Report - {host["hostname"]}</title>
    <style>
        :root {{
            --bg: #0f172a;
            --surface: #1e293b;
            --surface-card: #334155;
            --border: #475569;
            --text-main: #f8fafc;
            --text-dim: #94a3b8;
            --green: #22c55e;
            --yellow: #eab308;
            --red: #ef4444;
            --blue: #38bdf8;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
        body {{ background-color: var(--bg); color: var(--text-main); padding: 2rem; line-height: 1.5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 1.5rem; margin-bottom: 2rem; flex-wrap: wrap; gap: 1rem; }}
        .title h1 {{ font-size: 1.75rem; font-weight: 700; color: var(--blue); }}
        .title p {{ color: var(--text-dim); font-size: 0.9rem; margin-top: 0.25rem; }}
        .badge {{ padding: 0.5rem 1rem; border-radius: 9999px; font-weight: 700; font-size: 0.875rem; text-transform: uppercase; letter-spacing: 0.05em; }}
        .status-ok {{ background-color: rgba(34, 197, 94, 0.2); color: var(--green); border: 1px solid var(--green); }}
        .status-warn {{ background-color: rgba(234, 179, 8, 0.2); color: var(--yellow); border: 1px solid var(--yellow); }}
        .status-crit {{ background-color: rgba(239, 68, 68, 0.2); color: var(--red); border: 1px solid var(--red); }}
        
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1.5rem; margin-bottom: 2rem; }}
        .card {{ background-color: var(--surface); border: 1px solid var(--border); border-radius: 0.75rem; padding: 1.5rem; }}
        .card-label {{ color: var(--text-dim); font-size: 0.85rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; }}
        .card-val {{ font-size: 2rem; font-weight: 700; margin: 0.5rem 0; }}
        .card-sub {{ color: var(--text-dim); font-size: 0.85rem; }}

        .progress-bg {{ background: #0f172a; border-radius: 9999px; height: 10px; overflow: hidden; margin-top: 0.5rem; }}
        .progress-bar {{ height: 100%; border-radius: 9999px; transition: width 0.3s; }}
        .bar-ok {{ background-color: var(--green); }}
        .bar-warn {{ background-color: var(--yellow); }}
        .bar-crit {{ background-color: var(--red); }}
        .pct-text {{ font-size: 0.8rem; font-weight: 600; float: right; margin-top: 0.25rem; }}

        .section-title {{ font-size: 1.25rem; font-weight: 600; margin: 2rem 0 1rem; color: var(--blue); }}
        table {{ width: 100%; border-collapse: collapse; background: var(--surface); border-radius: 0.75rem; overflow: hidden; border: 1px solid var(--border); margin-bottom: 2rem; }}
        th, td {{ padding: 0.75rem 1rem; text-align: left; font-size: 0.875rem; }}
        th {{ background: rgba(0, 0, 0, 0.2); color: var(--text-dim); font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; border-bottom: 1px solid var(--border); }}
        tr:not(:last-child) td {{ border-bottom: 1px solid rgba(255, 255, 255, 0.05); }}
        
        .state-pill {{ padding: 0.2rem 0.5rem; border-radius: 4px; background: rgba(255, 255, 255, 0.1); font-size: 0.75rem; font-weight: 600; }}
        .cmd-cell {{ font-family: monospace; color: var(--text-dim); font-size: 0.8rem; max-width: 400px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
        code {{ background: rgba(0, 0, 0, 0.3); padding: 0.2rem 0.4rem; border-radius: 4px; font-family: monospace; color: #a5f3fc; }}
        
        .alert-crit {{ background: rgba(239, 68, 68, 0.1); color: #fca5a5; }}
        .alert-warn {{ background: rgba(234, 179, 8, 0.1); color: #fde047; }}
        .no-alerts {{ text-align: center; color: var(--green); font-weight: 500; padding: 1.5rem; }}
        .footer {{ text-align: center; color: var(--text-dim); font-size: 0.8rem; margin-top: 3rem; border-top: 1px solid var(--border); padding-top: 1.5rem; }}
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <div class="title">
                <h1>Linux System Health Report</h1>
                <p>Host: <strong>{host["hostname"]}</strong> &bull; OS: <strong>{host["os"]}</strong> &bull; Kernel: <strong>{host["kernel"]}</strong> &bull; Generated: {snapshot["timestamp"]}</p>
            </div>
            <div class="badge {badge_class}">
                Status: {overall_health.value}
            </div>
        </header>

        <section class="grid">
            <div class="card">
                <div class="card-label">CPU Utilization</div>
                <div class="card-val">{cpu_usage:.1f}%</div>
                <div class="progress-bg"><div class="progress-bar {cpu_bar_class}" style="width: {cpu_usage}%;"></div></div>
                <div class="card-sub" style="margin-top: 0.75rem;">{cpu.get("core_count", 1)} Cores | Load: {load.get("load_1m", 0):.2f}, {load.get("load_5m", 0):.2f}, {load.get("load_15m", 0):.2f}</div>
            </div>

            <div class="card">
                <div class="card-label">Memory (RAM)</div>
                <div class="card-val">{mem_usage:.1f}%</div>
                <div class="progress-bg"><div class="progress-bar {mem_bar_class}" style="width: {mem_usage}%;"></div></div>
                <div class="card-sub" style="margin-top: 0.75rem;">Used: {mem.get("used_human", "")} of {mem.get("total_human", "")}</div>
            </div>

            <div class="card">
                <div class="card-label">Network Throughput</div>
                <div class="card-val">{net.get("total_rx_kb_s", 0):.1f} <span style="font-size: 1rem;">KB/s</span></div>
                <div class="card-sub">RX: {net.get("total_rx_kb_s", 0):.1f} KB/s &bull; TX: {net.get("total_tx_kb_s", 0):.1f} KB/s</div>
            </div>

            <div class="card">
                <div class="card-label">System Uptime</div>
                <div class="card-val" style="font-size: 1.5rem; margin-top: 0.75rem;">{host["uptime"]}</div>
                <div class="card-sub">Total Processes: {procs.get("total_count", 0)} running</div>
            </div>
        </section>

        <h2 class="section-title">⚠️ Active System Alerts</h2>
        <table>
            <thead>
                <tr>
                    <th>Severity</th>
                    <th>Subsystem / Metric</th>
                    <th>Issue Description</th>
                    <th>Remediation Recommendation</th>
                </tr>
            </thead>
            <tbody>
                {rows_alerts}
            </div>
        </table>

        <h2 class="section-title">💾 Storage Filesystems & Inodes</h2>
        <table>
            <thead>
                <tr>
                    <th>Mount Point</th>
                    <th>Used / Total</th>
                    <th>Space Utilization</th>
                    <th>Inodes Used</th>
                </tr>
            </thead>
            <tbody>
                {rows_fs}
            </tbody>
        </table>

        <h2 class="section-title">🔥 Top Memory Consuming Processes</h2>
        <table>
            <thead>
                <tr>
                    <th>PID</th>
                    <th>Process Name</th>
                    <th>User</th>
                    <th>State</th>
                    <th>RSS Memory</th>
                    <th>Command</th>
                </tr>
            </thead>
            <tbody>
                {rows_procs}
            </tbody>
        </table>

        <footer class="footer">
            Generated by <strong>linux-sysmon</strong> &bull; Cloud & DevOps Portfolio Project &bull; Linux Systems Observability
        </footer>
    </div>
</body>
</html>
"""
