# ==============================================================================
# Multi-Stage Production Dockerfile for linux-sysmon
# Follows container security best practices: non-root user, slim base, zero root daemon.
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build & Dependency Wheel Cache
# ------------------------------------------------------------------------------
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ------------------------------------------------------------------------------
# Stage 2: Minimal Production Runtime
# ------------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

LABEL maintainer="Cloud & DevOps Engineering Portfolio"
LABEL description="Linux System Monitor and Telemetry Agent"

# Set environment defaults
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/home/sysmon/.local/bin:$PATH" \
    HOST_PROC="/host/proc" \
    HOST_SYS="/host/sys"

# Create non-root system user and group (UID 10001)
RUN groupadd -g 10001 sysmon && \
    useradd -u 10001 -g sysmon -s /bin/bash -m sysmon && \
    mkdir -p /app /reports /var/log/sysmon && \
    chown -R sysmon:sysmon /app /reports /var/log/sysmon

# Copy python packages from builder stage
COPY --from=builder --chown=sysmon:sysmon /root/.local /home/sysmon/.local

WORKDIR /app

# Copy application source code and default configuration
COPY --chown=sysmon:sysmon src/ /app/src/
COPY --chown=sysmon:sysmon config.default.yaml /app/config.yaml

ENV PYTHONPATH="/app/src"

USER 10001:10001

# Healthcheck probe using built-in check subcommand
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -m linux_sysmon check || exit 1

ENTRYPOINT ["python3", "-m", "linux_sysmon"]
CMD ["monitor"]
