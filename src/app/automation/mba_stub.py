from __future__ import annotations

"""Merch by Amazon automation skeleton (stub).

This is intentionally a *skeleton*:
- Login is human-in-the-loop (user logs in manually)
- After login, we can help fill forms/upload files where possible

Amazon changes flows frequently; build this as a resilient, step-based runner.
"""

from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import async_playwright, Page

from app.core.models import Job


@dataclass
class MBAConfig:
    headless: bool = False
    slow_mo_ms: int = 0


async def wait_for_user_login(page: Page) -> None:
    # You can implement this as: wait until a known element exists.
    # For now: user confirms via a manual pause.
    await page.pause()


async def fill_listing_stub(page: Page, job: Job) -> None:
    # TODO: Replace selectors with real ones from MBA UI.
    # Pattern:
    # await page.get_by_label("Title").fill(job.title)
    # await page.get_by_label("Brand name").fill(job.brand)
    # await page.get_by_label("Bullet Point 1").fill(job.bullet1)
    # await page.get_by_label("Bullet Point 2").fill(job.bullet2)
    # await page.get_by_label("Description").fill(job.description)
    # keywords... markets... products...
    pass


async def upload_design_stub(page: Page, png_path: Path) -> None:
    # TODO: Locate file input in MBA UI and set_input_files.
    # await page.set_input_files('input[type="file"]', str(png_path))
    pass


async def run_mba_stub(job: Job, cfg: MBAConfig = MBAConfig()) -> None:
    png = Path(job.image_path)
    if not png.exists():
        raise RuntimeError("PNG missing")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=cfg.headless, slow_mo=cfg.slow_mo_ms)

        # Persist session storage to reduce logins (still human-in-the-loop).
        storage_path = Path.home() / ".local" / "share" / "mba_uploader_assist" / "playwright" / "storage_state.json"
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        if storage_path.exists():
            context = await browser.new_context(storage_state=str(storage_path))
        else:
            context = await browser.new_context()

        page = await context.new_page()

        # Entry point (user logs in)
        await page.goto("https://merch.amazon.com/")
        await wait_for_user_login(page)

        # After login: navigate to create flow (stub)
        # await page.goto("https://merch.amazon.com/designs")

        await fill_listing_stub(page, job)
        await upload_design_stub(page, png)

        # Save session
        try:
            await context.storage_state(path=str(storage_path))
        except Exception:
            pass

        await browser.close()
