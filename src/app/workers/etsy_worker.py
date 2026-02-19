from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable

from playwright.sync_api import sync_playwright


@dataclass
class EtsyResult:
    card_id: int
    ok: bool
    message: str


class EtsySignals(QObject):
    progress = pyqtSignal(int, str)
    needs_human = pyqtSignal(int, str)  # card_id, instructions
    finished = pyqtSignal(object)  # EtsyResult


class EtsyTask(QRunnable):
    """Runs Etsy research in a worker thread.

    If Etsy blocks, we keep the browser open and wait until `continue_event` is set.
    """

    def __init__(self, card_id: int, query: str, out_dir: Path, continue_event: threading.Event):
        super().__init__()
        self.card_id = card_id
        self.query = query
        self.out_dir = out_dir
        self.continue_event = continue_event
        self.signals = EtsySignals()

    def run(self) -> None:
        try:
            self.out_dir.mkdir(parents=True, exist_ok=True)
            url = f"https://www.etsy.com/search?q={quote_plus(self.query)}"

            with sync_playwright() as p:
                # persistent session (own profile)
                user_data_dir = str((Path.home() / ".local" / "share" / "mba_uploader_assist" / "playwright" / "etsy_profile").resolve())
                browser = p.chromium.launch_persistent_context(user_data_dir=user_data_dir, headless=False)
                page = browser.new_page()

                self.signals.progress.emit(self.card_id, f"Open: {url}")
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_timeout(1500)

                body_txt = ""
                try:
                    body_txt = page.inner_text("body").lower()
                except Exception:
                    pass

                blocked = (
                    ("zugriff" in body_txt and "eingeschr" in body_txt)
                    or ("temporarily restricted" in body_txt)
                    or ("access denied" in body_txt)
                    or ("robot" in body_txt and "ip" in body_txt)
                    or ("captcha" in body_txt)
                )

                if blocked:
                    shot = self.out_dir / "etsy_block.png"
                    page.screenshot(path=str(shot), full_page=True)
                    self.signals.needs_human.emit(
                        self.card_id,
                        "Etsy block detected. Bitte im geöffneten Browser Captcha/Consent lösen. Danach in der App auf 'Continue Etsy' klicken.",
                    )
                    # wait for user
                    self.continue_event.wait(timeout=60 * 15)  # 15 min

                # capture results
                shot = self.out_dir / "etsy_results.png"
                page.screenshot(path=str(shot), full_page=True)
                self.signals.progress.emit(self.card_id, f"Saved: {shot}")

                try:
                    browser.close()
                except Exception:
                    pass

            self.signals.finished.emit(EtsyResult(self.card_id, True, "etsy ok"))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(EtsyResult(self.card_id, False, str(e)))
