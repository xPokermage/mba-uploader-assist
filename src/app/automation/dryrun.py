from __future__ import annotations

from pathlib import Path

from playwright.async_api import async_playwright

from app.core.models import Job


async def dry_run_upload(job: Job, headless: bool = False) -> None:
    """Dry-run target: local test page (scripts/test_target_server.py)

    This proves: file upload + fill title + submit.
    """

    png = Path(job.image_path)
    if not png.exists():
        raise RuntimeError("PNG missing")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        await page.goto("http://127.0.0.1:8765/")

        await page.set_input_files("input#file", str(png))
        await page.fill("input#title", job.title or "")
        await page.click("button#submit")

        await page.wait_for_timeout(500)
        text = await page.locator("#result").inner_text()
        if "OK" not in text:
            raise RuntimeError(f"unexpected result: {text}")

        await browser.close()
