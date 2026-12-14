#!/usr/bin/env python
"""Project-root entry point for Django commands."""

import os
from pathlib import Path
import sys


BACKEND_DIR = Path(__file__).resolve().parent / "backend"

sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.management import execute_from_command_line


if __name__ == "__main__":
    execute_from_command_line(sys.argv)
