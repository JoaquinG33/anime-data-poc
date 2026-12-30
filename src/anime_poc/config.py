"""Paths and identification. Data lives outside the repository by design."""

from __future__ import annotations

import os
from pathlib import Path

from . import __version__

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results"
VALIDATION_DIR = REPO_ROOT / "data" / "validation"

# Public contact URL required by the Wikimedia User-Agent policy. Never put an email here.
CONTACT_URL = os.environ.get("ANIME_POC_CONTACT", "https://github.com/JoaquinG33/anime-data-poc")
USER_AGENT = f"anime-data-poc-bot/{__version__} ({CONTACT_URL})"


def data_dir() -> Path:
    override = os.environ.get("ANIME_POC_DATA_DIR")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "anime-data-poc" / "data"
