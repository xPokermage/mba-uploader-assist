from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class AppPaths:
    base: Path
    db_path: Path
    designs_dir: Path
    exports_dir: Path


def default_paths(app_name: str = "mba_uploader_assist") -> AppPaths:
    # Cross-platform-ish user data dir
    home = Path.home()

    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", str(home))) / app_name
    elif os.uname().sysname.lower() == "darwin":  # type: ignore[attr-defined]
        base = home / "Library" / "Application Support" / app_name
    else:
        base = home / ".local" / "share" / app_name

    return AppPaths(
        base=base,
        db_path=base / "app.db",
        designs_dir=base / "designs",
        exports_dir=base / "exports",
    )
