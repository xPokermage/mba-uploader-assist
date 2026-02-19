from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import datetime


@dataclass
class LogLine:
    ts: str
    level: str
    msg: str


def now_iso() -> str:
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


class AppLogger:
    """Simple file logger (append-only). UI can also mirror messages."""

    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, level: str, msg: str) -> LogLine:
        line = LogLine(ts=now_iso(), level=level.upper(), msg=msg)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(f"{line.ts} [{line.level}] {line.msg}\n")
        return line

    def info(self, msg: str) -> LogLine:
        return self.write("INFO", msg)

    def warn(self, msg: str) -> LogLine:
        return self.write("WARN", msg)

    def error(self, msg: str) -> LogLine:
        return self.write("ERROR", msg)
