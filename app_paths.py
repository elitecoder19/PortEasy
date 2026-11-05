"""Resolve persistent application data outside PyInstaller's temporary bundle."""

import sys
from pathlib import Path


def project_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent
