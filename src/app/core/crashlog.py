from __future__ import annotations

import faulthandler
import os
import signal
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

try:
    from PyQt6.QtCore import QtMsgType, qInstallMessageHandler
except Exception:  # pragma: no cover
    QtMsgType = None  # type: ignore
    qInstallMessageHandler = None  # type: ignore


def _utc_ts() -> str:
    return datetime.now(timezone.utc).isoformat()


def install_crash_logger(log_dir: Path) -> Path:
    """Install a best-effort crash logger.

    Writes:
      - crash.log (python excepthook + Qt messages)
      - faulthandler traces for fatal signals when possible
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    crash_path = log_dir / "crash.log"

    # Open in append mode to preserve history
    f = open(crash_path, "a", encoding="utf-8", buffering=1)  # line-buffered
    f.write(f"\n=== session { _utc_ts() } pid={os.getpid()} ===\n")

    # Python exceptions
    def _excepthook(exc_type, exc, tb):  # noqa: ANN001
        try:
            f.write(f"\n[{_utc_ts()}] UNCAUGHT EXCEPTION\n")
            traceback.print_exception(exc_type, exc, tb, file=f)
            f.write("\n")
        except Exception:
            pass
        # also print to stderr
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _excepthook

    # Qt messages (warnings, etc.)
    if qInstallMessageHandler is not None and QtMsgType is not None:
        def _qt_handler(mode, context, message):  # noqa: ANN001
            try:
                f.write(f"[{_utc_ts()}] QT {int(mode)}: {message}\n")
            except Exception:
                pass
        try:
            qInstallMessageHandler(_qt_handler)
        except Exception:
            pass

    # Faulthandler: Python-level stack traces for fatal signals (best-effort)
    try:
        faulthandler.enable(file=f, all_threads=True)
        for sig in (signal.SIGSEGV, signal.SIGABRT, signal.SIGFPE, signal.SIGILL, signal.SIGBUS):
            try:
                faulthandler.register(sig, file=f, all_threads=True, chain=True)
            except Exception:
                pass
    except Exception:
        pass

    # Also mirror stderr to crash.log (helps when libs write to stderr)
    class _Tee:
        def __init__(self, *streams):
            self.streams = streams

        def write(self, s):
            for st in self.streams:
                try:
                    st.write(s)
                except Exception:
                    pass

        def flush(self):
            for st in self.streams:
                try:
                    st.flush()
                except Exception:
                    pass

    try:
        sys.stderr = _Tee(sys.stderr, f)  # type: ignore
    except Exception:
        pass

    return crash_path
