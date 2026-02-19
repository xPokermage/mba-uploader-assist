from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from app.core.settings import default_paths
from app.core.db import Db
from app.core.repo import JobRepo
from app.ui.main_window import MainWindow
from app.core.crashlog import install_crash_logger


def main() -> int:
    paths = default_paths()
    paths.base.mkdir(parents=True, exist_ok=True)
    paths.designs_dir.mkdir(parents=True, exist_ok=True)
    paths.exports_dir.mkdir(parents=True, exist_ok=True)

    # Crash logger
    crash_path = install_crash_logger(paths.base / "logs")

    db = Db(paths.db_path)
    repo = JobRepo(db)

    app = QApplication(sys.argv)
    # note for debugging
    try:
        sys.stderr.write(f"Crash log: {crash_path}\n")
    except Exception:
        pass
    win = MainWindow(repo)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
