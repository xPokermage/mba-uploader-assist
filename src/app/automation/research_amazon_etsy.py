from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

from playwright.async_api import async_playwright


@dataclass
class ResearchHit:
    source: str
    title: str
    url: str
    screenshot_path: str


async def research_amazon(query: str, out_dir: Path, headless: bool = False) -> list[ResearchHit]:
    out_dir.mkdir(parents=True, exist_ok=True)
    hits: list[ResearchHit] = []

    url = f"https://www.amazon.com/s?k={quote_plus(query)}&i=fashion-novelty"  # simple starting point

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)

        shot = out_dir / "amazon_results.png"
        await page.screenshot(path=str(shot), full_page=True)

        # try extract a few results
        cards = page.locator('div.s-result-item[data-component-type="s-search-result"]')
        n = min(await cards.count(), 5)
        for i in range(n):
            c = cards.nth(i)
            title = (await c.locator('h2 a span').first.inner_text()) if await c.locator('h2 a span').count() else ""
            href = await c.locator('h2 a').first.get_attribute('href') if await c.locator('h2 a').count() else ""
            full = f"https://www.amazon.com{href}" if href and href.startswith('/') else (href or "")
            hits.append(ResearchHit(source="amazon", title=title.strip(), url=full, screenshot_path=str(shot)))

        await browser.close()

    return hits


async def research_etsy(query: str, out_dir: Path, headless: bool = False) -> list[ResearchHit]:
    out_dir.mkdir(parents=True, exist_ok=True)
    hits: list[ResearchHit] = []

    url = f"https://www.etsy.com/search?q={quote_plus(query)}"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)

        # Detect common block page
        body_txt = ""
        try:
            body_txt = (await page.locator("body").inner_text()).lower()
        except Exception:
            pass

        blocked = (
            "zugriff" in body_txt and "eingeschr" in body_txt
        ) or ("temporarily restricted" in body_txt) or ("access denied" in body_txt)

        if blocked:
            # human-in-the-loop: let user solve it, then continue
            await page.pause()

        shot = out_dir / "etsy_results.png"
        await page.screenshot(path=str(shot), full_page=True)

        cards = page.locator('[data-listing-id] a.listing-link')
        n = min(await cards.count(), 5)
        for i in range(n):
            a = cards.nth(i)
            href = await a.get_attribute('href') or ""
            title = (await a.get_attribute('title')) or ""
            hits.append(ResearchHit(source="etsy", title=title.strip(), url=href, screenshot_path=str(shot)))

        await browser.close()

    return hits
