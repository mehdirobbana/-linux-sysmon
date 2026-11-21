# Linux System Monitor (`linux-sysmon`)

A production-grade Linux system resource monitor, threshold alerting engine, and executive reporter. Built from first principles to directly interface with Linux kernel virtual filesystems (`/proc` and `/sys`) with minimal overhead.

Designed as an end-to-end Cloud and DevOps portfolio project demonstrating Linux systems internals, container observability, systemd security hardening, 12-factor configuration, and automated CI/CD pipelines.

---

## Architecture Overview

```
                          ┌───────────────────────────┐
                          │   Linux Kernel Subsystems  │
                          │ (/proc, /sys, statvfs)   │
                          └─────────────┬─────────────┘
                                        │
                                        ▼
    ┌───────────────────────────────────────────────────────────────────────┐
    │                      linux-sysmon Metrics Collectors                  │
    │  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  ┌─────────────┐ │
    │  │ CPUCollector │  │ MemCollector │  │DiskCollector│  │NetCollector │ │
    │  │ (/proc/stat, │  │(/proc/meminfo│  │ (statvfs,   │  │(/proc/net/  │ │
    │  │  loadavg)    │  │ MemAvailable)│  │  diskstats) │  │   dev)      │ │
    │  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘  └──────┬──────┘ │
    │         │                 │                 │                │        │
    │         └────────────┬────┴─────────────────┴────────────────┘        │
    │                      ▼                                                │
    │             ┌─────────────────┐                                       │
    │             │ ProcessCollector│ (/proc/[pid]/status & cmdline)        │
    │             └────────┬────────┘                                       │
    └──────────────────────┼────────────────────────────────────────────────┘
                           ▼
            ┌──────────────────────────────┐
            │     SystemMetricsManager     │ (Aggregates snapshot + host metadata)
            └──────────────┬───────────────┘
                           │
            ┌──────────────┴───────────────┐
            ▼                              ▼
 ┌──────────────────────┐       ┌──────────────────────────────────────────┐
 │     AlertEngine      │       │                Reporters                 │
 │ (Evaluates warning & │       │ 1. TerminalReporter (Rich / ANSI UI)     │
 │  critical thresholds)│       │ 2. JsonReporter (NDJSON log streaming)   │
 └──────────┬───────────┘       │ 3. HtmlReporter (Executive HTML report)  │
            │                   └──────────────────────────────────────────┘
            ▼
 ┌──────────────────────┐
 │    AlertNotifier     │
 │ (File log, webhook,  │
 │  alert sinks)        │
 └──────────────────────┘
```

---

## Core Capabilities

- **Zero-Dependency Kernel Parsing**: Parses `/proc/stat`, `/proc/meminfo`, `/proc/loadavg`, `/proc/diskstats`, `/proc/net/dev`, and `/proc/[pid]/status` directly.
- **Accurate Linux Metric Mathematics**:
  - **CPU Utilization**: Computes delta jiffies across sampling windows (`user`, `nice`, `system`, `idle`, `iowait`, `irq`, `softirq`, `steal`).
  - **Modern Memory Accounting**: Uses `MemAvailable` instead of naive `MemFree` to account for kernel page caches and buffers.
  - **Inode Exhaustion Tracking**: Monitors filesystem inode limits alongside disk space to catch hidden storage outages.
  - **Network & Disk I/O Deltas**: Measures real-time read/write throughput and packet rates.
- **Top Process Identification**: Scans the `/proc/[pid]` virtual tree to pinpoint exact processes causing resource saturation.
- **Multi-Level Threshold Alerting**: Evaluates metrics against configurable `WARNING` and `CRITICAL` levels with automated remediation recommendations.
- **12-Factor Configuration**: Seamless configuration hierarchy: built-in defaults -> YAML configuration file -> environment variable overrides (`SYSMON_*`, `HOST_PROC`).
- **Production Packaging & DevOps Artifacts**:
  - `systemd` service unit with Linux security sandboxing directives (`NoNewPrivileges`, `ProtectSystem`, `PrivateTmp`).
  - Multi-stage `Dockerfile` with unprivileged runtime user and container healthcheck probe.
  - `docker-compose.yml` demonstrating host `/proc` volume mounting.
  - GitHub Actions CI matrix running automated tests and linting across Python 3.10 through 3.13.

---

## Project Structure

```
linux-system-monitor/
├── .github/workflows/
│   └── ci.yml                 # Automated testing & linting across Python matrix
├── docker/
│   ├── Dockerfile             # Multi-stage container with non-root security
│   └── docker-compose.yml     # Host /proc & /sys mount configuration
├── systemd/
│   └── linux-sysmon.service   # Hardened system service definition
├── src/
│   └── linux_sysmon/
│       ├── __init__.py
│       ├── __main__.py        # Entry point for python -m linux_sysmon
│       ├── cli.py             # Command line interface & argument routing
│       ├── config.py          # 12-factor configuration & env overrides
│       ├── collectors/        # Subsystem collectors
│       │   ├── base.py        # Base collector class & safe /proc reader
│       │   ├── cpu.py         # /proc/stat delta math & load averages
│       │   ├── memory.py      # /proc/meminfo & MemAvailable logic
│       │   ├── disk.py        # statvfs space, inodes & diskstats I/O
│       │   ├── network.py     # /proc/net/dev RX/TX throughput
│       │   ├── process.py     # /proc/[pid] inspection & top RSS consumers
│       │   └── factory.py     # Aggregator & host metadata manager
│       ├── alerts/
│       │   ├── engine.py      # Threshold evaluation & status resolution
│       │   └── notifier.py    # Log file & webhook alert dispatcher
│       └── reporters/
│           ├── terminal.py    # Rich terminal dashboard with progress bars
│           ├── json_reporter.py # JSON snapshot & NDJSON streaming formatter
│           └── html_reporter.py # Standalone executive HTML report generator
├── tests/
│   ├── fixtures/              # Real Linux /proc snapshots for testing
│   ├── test_collectors.py     # Metric parsing & delta verification
│   ├── test_alerts.py         # Threshold trigger & severity tests
│   └── test_config.py         # Config hierarchy & env override tests
├── config.default.yaml        # Documented configuration template
├── Makefile                   # Developer automation tasks
├── pyproject.toml             # Modern packaging metadata
└── README.md
```

---

## Quick Start

### 1. Installation

Clone the repository and install requirements:

```bash
git clone https://github.com/your-username/linux-system-monitor.git
cd linux-system-monitor
pip install -r requirements.txt
```

### 2. Run Single Snapshot

Display the formatted terminal dashboard:

```bash
python -m linux_sysmon snapshot
```

Output structured JSON (ready for log forwarders like Fluentbit or Vector):

```bash
python -m linux_sysmon snapshot --format json
```

### 3. Generate Executive HTML Health Report

Generate a standalone, styled HTML report:

```bash
python -m linux_sysmon report --output health_report.html
```

### 4. Continuous Real-Time Monitoring

Start the real-time terminal dashboard with auto-refresh:

```bash
python -m linux_sysmon monitor --interval 3.0
```

Or stream Newline-Delimited JSON (NDJSON) telemetry:

```bash
python -m linux_sysmon monitor --interval 5.0 --stream-json
```

### 5. Run Health Probe (Container / Orchestrator Liveness)

Exits with standard monitoring status codes (`0 = OK`, `1 = WARNING`, `2 = CRITICAL`):

```bash
python -m linux_sysmon check
echo $?
```

---

## Configuration

Configuration values are resolved in the following priority order:
1. Environment variables (`SYSMON_*`, `HOST_PROC`)
2. Configuration file (`config.yaml` or `/etc/linux-sysmon/config.yaml`)
3. Built-in defaults

### Environment Variable Reference

| Variable | Description | Default |
| :--- | :--- | :--- |
| `SYSMON_INTERVAL` | Monitor sampling interval in seconds | `3.0` |
| `SYSMON_CPU_WARN` | CPU warning threshold percentage | `75.0` |
| `SYSMON_CPU_CRIT` | CPU critical threshold percentage | `90.0` |
| `SYSMON_MEM_WARN` | RAM warning threshold percentage | `80.0` |
| `SYSMON_MEM_CRIT` | RAM critical threshold percentage | `90.0` |
| `SYSMON_DISK_WARN`| Disk space warning threshold percentage | `80.0` |
| `SYSMON_DISK_CRIT`| Disk space critical threshold percentage| `90.0` |
| `HOST_PROC` | Path to host `/proc` mount (in Docker) | `/proc` |
| `HOST_SYS` | Path to host `/sys` mount (in Docker) | `/sys` |

---

## Production Deployment

### Option A: Linux `systemd` Service

Deploy `linux-sysmon` as a native background service with defense-in-depth isolation:

```bash
# 1. Create dedicated system user
sudo useradd -r -s /bin/false sysmon
sudo mkdir -p /var/log/linux-sysmon
sudo chown -R sysmon:sysmon /var/log/linux-sysmon

# 2. Install service unit
sudo cp systemd/linux-sysmon.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now linux-sysmon

# 3. Check live logs
journalctl -u linux-sysmon -f
```

### Option B: Docker Container

When containerizing a monitoring agent, the container runs in its own PID and mount namespaces. To inspect the actual host machine, mount `/proc` and `/sys` read-only:

```bash
docker run -d \
  --name linux-sysmon \
  --restart unless-stopped \
  --read-only \
  -v /proc:/host/proc:ro \
  -v /sys:/host/sys:ro \
  -e HOST_PROC=/host/proc \
  -e HOST_SYS=/host/sys \
  linux-sysmon:latest
```

Or using Docker Compose:

```bash
docker compose -f docker/docker-compose.yml up -d
```

---

## Interview Guide: Technical Deep-Dive

During technical interviews for Cloud, DevOps, and Site Reliability Engineering roles, this project provides concrete evidence of your systems knowledge. Here are key discussion topics:

### 1. How does CPU percentage calculation work under the hood in Linux?
- The Linux kernel tracks time spent by the CPU in ticks ("jiffies") across various execution states in `/proc/stat`.
- CPU utilization is not an instantaneous number. It is calculated by taking two snapshots separated by a time delta $\Delta t$ and computing:
  $$\text{Usage \%} = 100 \times \frac{\Delta \text{Active Time}}{\Delta \text{Total Time}}$$
- Where active time includes `user`, `nice`, `system`, `irq`, `softirq`, and `steal`. Idle time includes `idle` and `iowait`.

### 2. Why is calculating used memory as `Total - Free` incorrect on modern Linux?
- Linux employs aggressive page caching: unused physical RAM is automatically used to cache disk blocks (`Buffers` and `Cached`) to accelerate I/O.
- If applications request memory, the kernel immediately evicts this cache.
- Using `Total - Free` will falsely report that memory is almost exhausted.
- Starting in Linux 3.14, the kernel exports `MemAvailable` in `/proc/meminfo`, which estimates how much RAM can actually be allocated without swapping. Our collector computes:
  $$\text{Used Memory} = \text{MemTotal} - \text{MemAvailable}$$

### 3. What does Linux "Load Average" represent?
- Load average (1, 5, 15 minutes) is the exponential moving average of threads in two specific states:
  1. **Runnable threads** (`R` state): Actively using or waiting for CPU time.
  2. **Uninterruptible sleep threads** (`D` state): Blocked waiting for hardware I/O (typically disk or network storage).
- High load with low CPU usage indicates an I/O bottleneck, not CPU exhaustion.

### 4. Why is monitoring Inodes as important as monitoring disk space?
- In Linux filesystems (ext4, xfs), each file or directory requires an inode (index node) storing metadata.
- If a server creates millions of zero-byte temporary files or tiny cache items, it can exhaust 100% of available inodes while having hundreds of gigabytes of free disk space.
- Any subsequent write operation fails with `No space left on device`. `linux-sysmon` explicitly checks inode percentage to prevent this outage scenario.

### 5. How do you monitor host metrics from inside a Docker container?
- By default, a container's `/proc` represents the container namespace, not the underlying VM or physical host.
- In production (similar to Prometheus `node-exporter`), we mount the host's `/proc` as a read-only volume (`-v /proc:/host/proc:ro`) and configure the application to read from that directory via the `HOST_PROC` environment variable.

### 6. What security hardening practices were applied to the `systemd` service?
- The service runs as a non-root system user (`sysmon`).
- `NoNewPrivileges=true` prevents privilege escalation.
- `ProtectSystem=strict` makes system directories read-only.
- `ProtectHome=true` isolates user directories.
- `PrivateTmp=true` creates an isolated `/tmp` namespace.

---

## Testing

The test suite runs against mocked `/proc` virtual filesystem fixtures, allowing test verification on any operating system:

```bash
# Run unit tests
python -m unittest discover -s tests -v

# Run code style & lint checks
ruff check .
```

---

## Author

Created as a foundational Cloud & DevOps engineering portfolio project.
