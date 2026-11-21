.PHONY: help install dev-install test lint format run snapshot report check docker-build docker-run clean

PYTHON ?= python3
PIP ?= pip3

help:
	@echo "======================================================================"
	@echo "Linux System Monitor (linux-sysmon) - Developer Automation"
	@echo "======================================================================"
	@echo "  make install        Install runtime dependencies"
	@echo "  make dev-install    Install runtime and development/testing tools"
	@echo "  make test           Run full automated unit test suite"
	@echo "  make lint           Check code quality with ruff"
	@echo "  make format         Auto-format code with ruff"
	@echo "  make snapshot       Run single system snapshot dashboard"
	@echo "  make report         Generate standalone executive HTML health report"
	@echo "  make monitor        Start real-time continuous terminal dashboard"
	@echo "  make check          Run monitoring healthcheck probe"
	@echo "  make docker-build   Build production multi-stage Docker container"
	@echo "  make docker-run     Run containerized monitor with host /proc mounted"
	@echo "  make clean          Clean temporary files and cache"
	@echo "======================================================================"

install:
	$(PIP) install -r requirements.txt

dev-install: install
	$(PIP) install -r requirements-dev.txt

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

lint:
	$(PYTHON) -m ruff check .

format:
	$(PYTHON) -m ruff format .
	$(PYTHON) -m ruff check --fix .

snapshot:
	PYTHONPATH=src $(PYTHON) -m linux_sysmon snapshot

report:
	PYTHONPATH=src $(PYTHON) -m linux_sysmon report --output sysmon_report.html
	@echo "[*] Report generated at sysmon_report.html"

monitor:
	PYTHONPATH=src $(PYTHON) -m linux_sysmon monitor

check:
	PYTHONPATH=src $(PYTHON) -m linux_sysmon check

docker-build:
	docker build -f docker/Dockerfile -t linux-sysmon:latest .

docker-run:
	docker run --rm -it \
		-v /proc:/host/proc:ro \
		-v /sys:/host/sys:ro \
		-e HOST_PROC=/host/proc \
		-e HOST_SYS=/host/sys \
		linux-sysmon:latest monitor

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .ruff_cache htmlcov sysmon_report.html alerts.log
