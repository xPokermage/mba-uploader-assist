from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus
import re

from playwright.async_api import async_playwright


@dataclass
class MBAHit:
    url: str
    title: str
    brand: str
    bsr_text: str
    screenshot_path: str


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


async def _set_zip_10001(page, zip_code: str = "10001") -> None:
    # Best-effort, Amazon UI changes a lot.
    # 1) Open location popover
    try:
        await page.get_by_role("link", name=re.compile(r"Deliver to", re.I)).click(timeout=3000)
    except Exception:
        try:
            await page.locator('#nav-global-location-popover-link').click(timeout=3000)
        except Exception:
            return

    # 2) Fill zip
    try:
        inp = page.locator('#GLUXZipUpdateInput')
        await inp.fill(zip_code, timeout=5000)
        await page.locator('#GLUXZipUpdate').click(timeout=5000)
        # sometimes confirm
        try:
            await page.locator('#GLUXConfirmClose').click(timeout=3000)
        except Exception:
            pass
        await page.wait_for_timeout(1200)
    except Exception:
        # fallback: some locales use different ids
        return


async def search_mba_top3(query: str, out_dir: Path, zip_code: str = "10001", headless: bool = False) -> list[MBAHit]:
    out_dir.mkdir(parents=True, exist_ok=True)
    hits: list[MBAHit] = []

    search_url = f"https://www.amazon.com/s?k={quote_plus(query)}&i=fashion-novelty"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()

        await page.goto("https://www.amazon.com/", wait_until="domcontentloaded")
        await page.wait_for_timeout(1000)
        await _set_zip_10001(page, zip_code=zip_code)

        await page.goto(search_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)

        # screenshot results
        res_shot = out_dir / "amazon_search_results.png"
        await page.screenshot(path=str(res_shot), full_page=True)

        # collect candidate product urls
        cards = page.locator('div.s-result-item[data-component-type="s-search-result"] h2 a')
        n = min(await cards.count(), 20)
        urls: list[str] = []
        for i in range(n):
            href = await cards.nth(i).get_attribute('href')
            if not href:
                continue
            if href.startswith('/'):
                href = 'https://www.amazon.com' + href
            if href not in urls:
                urls.append(href)

        # open PDPs until 3 MBA hits found
        for idx, url in enumerate(urls, start=1):
            if len(hits) >= 3:
                break
            pdp = await browser.new_page()
            await pdp.goto(url, wait_until="domcontentloaded")
            await pdp.wait_for_timeout(1200)

            body_txt = ""
            try:
                body_txt = (await pdp.locator('body').inner_text()).lower()
            except Exception:
                pass

            is_mba = "merch on demand" in body_txt
            if not is_mba:
                await pdp.close()
                continue

            # extract title/brand
            title = ""
            brand = ""
            try:
                title = _clean(await pdp.locator('#productTitle').inner_text())
            except Exception:
                pass
            try:
                brand = _clean(await pdp.locator('#bylineInfo').inner_text())
            except Exception:
                pass

            # extract BSR section (best effort)
            bsr_text = ""
            try:
                bullets = _clean(await pdp.locator('#detailBulletsWrapper_feature_div').inner_text())
                m = re.search(r"Best Sellers Rank.*", bullets, re.I)
                if m:
                    bsr_text = m.group(0)[:400]
            except Exception:
                pass
            if not bsr_text:
                try:
                    full = _clean(body_txt)
                    m = re.search(r"best sellers rank.{0,300}", full, re.I)
                    if m:
                        bsr_text = m.group(0)[:400]
                except Exception:
                    pass

            shot = out_dir / f"pdp_{len(hits)+1}.png"
            await pdp.screenshot(path=str(shot), full_page=True)

            hits.append(MBAHit(url=url, title=title, brand=brand, bsr_text=bsr_text, screenshot_path=str(shot)))
            await pdp.close()

        await browser.close()

    # write summary
    try:
        import json
        (out_dir / 'top3.json').write_text(json.dumps([h.__dict__ for h in hits], ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception:
        pass

    return hits
