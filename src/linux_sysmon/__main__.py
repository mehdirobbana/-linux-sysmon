"""Main module entry point for python -m linux_sysmon."""

import sys

from linux_sysmon.cli import main

if __name__ == "__main__":
    sys.exit(main())
