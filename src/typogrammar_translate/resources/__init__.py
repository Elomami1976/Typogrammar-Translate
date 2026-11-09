"""Bundled resources (icons, branding)."""

from __future__ import annotations

import sys
from pathlib import Path


def resources_root() -> Path:
    """Location of resources both from source and inside a PyInstaller bundle."""
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root) / "typogrammar_translate" / "resources"
    return Path(__file__).resolve().parent


def resource_path(relative: str) -> Path:
    return resources_root() / relative
