"""
JSON Reporter.
Formats system snapshots, alerts, and metadata into structured JSON / NDJSON.
Ideal for log pipelines (Fluentd, Vector, Logstash, CloudWatch, Datadog).
"""

from __future__ import annotations

import json
from typing import Any

from linux_sysmon.alerts.engine import Alert, Severity


class JsonReporter:
    """Serializes system telemetry and alerts into JSON data payloads."""

    def format_payload(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
        indent: int | None = 2,
    ) -> str:
        """Create a complete unified JSON payload."""
        payload = {
            "version": "1.0.0",
            "status": overall_health.value,
            "has_alerts": len(alerts) > 0,
            "alerts": [a.to_dict() for a in alerts],
            "telemetry": snapshot,
        }
        return json.dumps(payload, indent=indent, default=str)

    def format_ndjson(
        self,
        snapshot: dict[str, Any],
        alerts: list[Alert],
        overall_health: Severity,
    ) -> str:
        """Format as a single line for NDJSON streaming logs."""
        return self.format_payload(snapshot, alerts, overall_health, indent=None)
