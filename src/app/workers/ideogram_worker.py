from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable

from app.automation.ideogram_client import IdeogramClient


@dataclass
class IdeogramResult:
    ok: bool
    message: str
    out_paths: list[str]


class IdeogramSignals(QObject):
    progress = pyqtSignal(str)
    finished = pyqtSignal(object)  # IdeogramResult


class IdeogramTask(QRunnable):
    def __init__(
        self,
        prompt: str,
        out_dir: Path,
        variants: int = 1,
        bg_mode: str = "auto",
        reference_image: Path | None = None,
    ):
        super().__init__()
        self.prompt = prompt
        self.out_dir = out_dir
        self.variants = variants
        self.bg_mode = bg_mode
        self.reference_image = reference_image
        self.signals = IdeogramSignals()

    def run(self) -> None:
        try:
            client = IdeogramClient()
            self.signals.progress.emit("Ideogram: generating…")
            res = client.generate(
                prompt=self.prompt,
                variants=self.variants,
                rendering_speed="TURBO",
                style_type="AUTO",
                reference_image=self.reference_image,
            )

            out_paths: list[str] = []
            for idx, url in enumerate(res.urls, start=1):
                out_path = self.out_dir / f"ideo_{idx}.png"
                self.signals.progress.emit(f"Ideogram: downloading {idx}/{len(res.urls)}")
                client.download(url, out_path)
                out_paths.append(str(out_path))

            # persist raw response
            try:
                (self.out_dir / "ideogram_response.json").write_text(
                    json.dumps(res.raw, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            except Exception:
                pass

            self.signals.finished.emit(IdeogramResult(True, "ok", out_paths))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(IdeogramResult(False, str(e), []))
