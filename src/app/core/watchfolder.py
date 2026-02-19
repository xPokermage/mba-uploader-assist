from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class WatchFolderConfig:
    path: Path
    enabled: bool = False


def default_watch_folder() -> Path:
    return Path.home() / "Downloads" / "mba-watch"
