"""
Alert Dispatcher and Notification Sinks.
Delivers alert events to console, log files, or webhook endpoints (Slack, Discord, PagerDuty).
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from linux_sysmon.alerts.engine import Alert, Severity
from linux_sysmon.config import AppConfig

logger = logging.getLogger("linux_sysmon.alerts")


class AlertNotifier:
    """Dispatches detected alerts to configured destinations."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def dispatch(self, alerts: list[Alert]) -> None:
        """Route alerts to active destinations."""
        if not self.config.alerts.enabled or not alerts:
            return

        min_severity = self.config.alerts.min_severity
        filtered = [
            a
            for a in alerts
            if self._severity_rank(a.severity) >= self._severity_rank(min_severity)
        ]

        if not filtered:
            return

        self._log_to_file(filtered)

        if self.config.alerts.webhook_url:
            self._send_webhook(filtered)

    @staticmethod
    def _severity_rank(sev: Severity | str) -> int:
        ranks = {"OK": 0, "INFO": 1, "WARNING": 2, "CRITICAL": 3}
        val = sev.value if isinstance(sev, Severity) else str(sev).upper()
        return ranks.get(val, 1)

    def _log_to_file(self, alerts: list[Alert]) -> None:
        """Append alerts to the configured log file in JSON format."""
        log_file = self.config.alerts.log_file
        if not log_file:
            return

        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.writelines(json.dumps(alert.to_dict()) + "\n" for alert in alerts)
        except OSError as e:
            logger.warning("Could not write to alert log file %s: %s", log_file, e)

    def _send_webhook(self, alerts: list[Alert]) -> None:
        """Send alert notification payload to HTTP webhook (Slack, Teams, webhook receiver)."""
        url = self.config.alerts.webhook_url
        if not url:
            return

        payload = {
            "title": f"🚨 [linux-sysmon] {len(alerts)} System Alert(s) Triggered",
            "alerts": [a.to_dict() for a in alerts],
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "linux-sysmon/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status >= 400:
                    logger.warning("Webhook returned HTTP status %s", resp.status)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            logger.warning("Failed to deliver alert webhook: %s", e)
