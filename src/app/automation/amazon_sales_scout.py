from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from urllib.parse import quote_plus
import json
import re

from playwright.async_api import async_playwright


STOPWORDS = {
    "a","an","the","and","or","but","if","then","else","for","to","of","in","on","at","by","with","from",
    "gift","gifts","shirt","tshirt","t-shirt","tee","tees","t","s","women","womens","men","mens","youth","kids",
    "funny","cute","vintage","retro","graphic","novelty","tee","tshirt","t-shirts","shirts","tank","top","hoodie","sweatshirt",
}


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _words(title: str) -> list[str]:
    t = re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())
    parts = [p for p in t.split() if p and p not in STOPWORDS and len(p) > 2]
    return parts


def _parse_price(whole: str | None, frac: str | None) -> float | None:
    if not whole:
        return None
    w = re.sub(r"[^0-9]", "", whole)
    f = re.sub(r"[^0-9]", "", frac or "")
    if not w:
        return None
    if f:
        return float(f"{w}.{f[:2]}")
    return float(w)


def _parse_reviews(s: str | None) -> int | None:
    if not s:
        return None
    s = s.replace(",", "")
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def _parse_rating(s: str | None) -> float | None:
    # e.g. '4.7 out of 5 stars'
    if not s:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    return float(m.group(1)) if m else None


async def _set_zip(page, zip_code: str = "10001") -> None:
    try:
        await page.locator('#nav-global-location-popover-link').click(timeout=3000)
    except Exception:
        try:
            await page.get_by_role("link", name=re.compile(r"Deliver to", re.I)).click(timeout=3000)
        except Exception:
            return

    try:
        inp = page.locator('#GLUXZipUpdateInput')
        await inp.fill(zip_code, timeout=5000)
        await page.locator('#GLUXZipUpdate').click(timeout=5000)
        try:
            await page.locator('#GLUXConfirmClose').click(timeout=3000)
        except Exception:
            pass
        await page.wait_for_timeout(1200)
    except Exception:
        return


@dataclass
class ScoutItem:
    rank: int
    asin: str
    title: str
    url: str
    price: float | None
    rating: float | None
    reviews: int | None
    is_sponsored: bool
    mba_hint: bool
    thumb_path: str
    tags: list[str]
    label: str  # Gem/High Runner/Price Leader/Normal


async def collect_top20_items(query: str, out_dir: Path, zip_code: str = "10001", headless: bool = False) -> list[ScoutItem]:
    out_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir = out_dir / "thumbs"
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    search_url = f"https://www.amazon.com/s?k={quote_plus(query)}&i=fashion-novelty"

    async with async_playwright() as p:
        # Use a persistent profile to reduce Amazon friction and allow human-in-the-loop when needed.
        profile_dir = out_dir / "_pw_profile"
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
            viewport={"width": 1400, "height": 900},
            locale="en-US",
        )
        page = context.pages[0] if context.pages else await context.new_page()

        await page.goto("https://www.amazon.com/", wait_until="domcontentloaded")
        await page.wait_for_timeout(800)
        await _set_zip(page, zip_code=zip_code)

        await page.goto(search_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1200)

        # Accept cookies / consent if present
        try:
            btn = page.locator('#sp-cc-accept').first
            if await btn.count() > 0:
                await btn.click(timeout=2000)
                await page.wait_for_timeout(800)
        except Exception:
            pass

        # Wait for results to appear (or fail with debug artifacts)
        try:
            await page.wait_for_selector('div.s-result-item[data-component-type="s-search-result"]', timeout=30000)
        except Exception:
            # debug artifacts
            try:
                await page.screenshot(path=str(out_dir / "error_page.png"), full_page=True)
            except Exception:
                pass
            try:
                (out_dir / "error_page.html").write_text(await page.content(), encoding="utf-8")
            except Exception:
                pass
            title = ""
            try:
                title = await page.title()
            except Exception:
                pass
            raise RuntimeError(f"Amazon search results not found (possible captcha/consent). Page title: {title}")

        # full page screenshot for reference
        await page.screenshot(path=str(out_dir / "search_results.png"), full_page=True)

        async def _collect_once() -> list[ScoutItem]:
            results = page.locator('div.s-result-item[data-component-type="s-search-result"]')
            n = await results.count()

            # debug: capture basic DOM counts
            try:
                dbg = {
                    "n_results": n,
                    "n_title_links": await page.locator('div.s-result-item[data-component-type="s-search-result"] a.a-link-normal.s-underline-text').count(),
                    "n_h2a": await page.locator('div.s-result-item[data-component-type="s-search-result"] h2 a').count(),
                    "n_img": await page.locator('div.s-result-item[data-component-type="s-search-result"] img.s-image').count(),
                }
                (out_dir / "debug_counts.json").write_text(json.dumps(dbg, indent=2), encoding="utf-8")
            except Exception:
                pass

            items: list[ScoutItem] = []
            seen_asin: set[str] = set()

            for i in range(n):
                if len(items) >= 20:
                    break

                r = results.nth(i)

                asin = ((await r.get_attribute('data-asin')) or "").strip()
                if asin and asin in seen_asin:
                    continue

                # Product link (best-effort)
                a_loc = r.locator("a[href*='/dp/'], a[href*='/gp/product/']")
                try:
                    a_cnt = await a_loc.count()
                    if a_cnt == 0:
                        continue
                except Exception:
                    continue

                a = a_loc.first
                try:
                    href = await a.get_attribute('href', timeout=2000)
                except Exception:
                    continue
                if not href:
                    continue

                url = href
                if url.startswith('/'):
                    url = 'https://www.amazon.com' + url

                if not asin:
                    m_asin = re.search(r"/dp/([A-Z0-9]{10})", url) or re.search(r"/gp/product/([A-Z0-9]{10})", url)
                    if m_asin:
                        asin = m_asin.group(1)
                    else:
                        asin = f"row_{i}"

                if asin in seen_asin:
                    continue

                title = ""
                try:
                    # Title is usually a span near the link, not inside it
                    candidates = [
                        r.locator('span.a-size-base-plus.a-color-base.a-text-normal').first,
                        r.locator('span.a-size-medium.a-color-base.a-text-normal').first,
                        r.locator('h2 span').first,
                    ]
                    for c in candidates:
                        try:
                            if await c.count() > 0:
                                ttxt = _clean(await c.inner_text(timeout=2000))
                                if ttxt and not re.fullmatch(r"\(?\d+\)?", ttxt):
                                    title = ttxt
                                    break
                        except Exception:
                            pass
                    if not title:
                        title = _clean(await a.inner_text(timeout=2000))
                except Exception:
                    title = ""

                # Fallback: derive a readable title from the URL slug if we only captured a short brand-like token
                if title and (len(title) < 12 or " " not in title):
                    try:
                        mslug = re.search(r"amazon\.com/([^/]+)/dp/", url)
                        if mslug:
                            slug = mslug.group(1)
                            slug = slug.replace('-', ' ')
                            slug = re.sub(r"\s+", " ", slug).strip()
                            if len(slug) > len(title):
                                title = slug
                    except Exception:
                        pass

                # sponsored? (best-effort)
                is_sponsored = False
                try:
                    if await r.locator('span').filter(has_text=re.compile(r"^Sponsored$", re.I)).count() > 0:
                        is_sponsored = True
                except Exception:
                    is_sponsored = False

                # price
                whole = None
                frac = None
                try:
                    whole = await r.locator('span.a-price-whole').first.inner_text(timeout=500)
                except Exception:
                    pass
                try:
                    frac = await r.locator('span.a-price-fraction').first.inner_text(timeout=500)
                except Exception:
                    pass
                price = _parse_price(whole, frac)

                # rating + reviews
                rating = None
                reviews = None
                try:
                    alt = await r.locator('span.a-icon-alt').first.inner_text(timeout=500)
                    rating = _parse_rating(alt)
                except Exception:
                    pass
                try:
                    rev_txt = await r.locator('span.a-size-base.s-underline-text').first.inner_text(timeout=500)
                    reviews = _parse_reviews(rev_txt)
                except Exception:
                    pass

                # thumb screenshot (best effort)
                thumb_path = thumbs_dir / f"{len(items)+1:02d}_{asin}.png"
                try:
                    img = r.locator('img.s-image').first
                    await img.scroll_into_view_if_needed(timeout=2000)
                    await img.screenshot(path=str(thumb_path))
                except Exception:
                    try:
                        await r.screenshot(path=str(thumb_path))
                    except Exception:
                        pass

                mba_hint = False
                try:
                    t = (await r.inner_text()).lower()
                    mba_hint = "merch on demand" in t
                except Exception:
                    pass

                items.append(
                    ScoutItem(
                        rank=len(items) + 1,
                        asin=asin,
                        title=title,
                        url=url,
                        price=price,
                        rating=rating,
                        reviews=reviews,
                        is_sponsored=is_sponsored,
                        mba_hint=mba_hint,
                        thumb_path=str(thumb_path),
                        tags=[],
                        label="Normal",
                    )
                )
                seen_asin.add(asin)

            return items

        # Human-in-the-loop retry loop: if Amazon shows overlays/robot checks, let the user fix it.
        items: list[ScoutItem] = []
        for attempt in range(1, 4):
            items = await _collect_once()
            if len(items) > 0:
                break
            # dump debug + wait for user to interact with the opened browser window
            try:
                await page.screenshot(path=str(out_dir / f"error_or_empty_attempt_{attempt}.png"), full_page=True)
            except Exception:
                pass
            try:
                (out_dir / f"error_or_empty_attempt_{attempt}.html").write_text(await page.content(), encoding="utf-8")
            except Exception:
                pass
            # give user time to click consent/solve robot check, then retry
            await page.wait_for_timeout(20000)

        await context.close()

    # If nothing collected, dump additional debug to help diagnose selector issues
    if len(items) == 0:
        try:
            (out_dir / "debug_note.txt").write_text(
                "Collected 0 items after retries. See error_or_empty_attempt_*.png/html.",
                encoding="utf-8",
            )
        except Exception:
            pass

    # keyword ranking
    freq: dict[str, int] = {}
    title_words: list[list[str]] = []
    for it in items:
        ws = _words(it.title)
        title_words.append(ws)
        for w in ws:
            freq[w] = freq.get(w, 0) + 1

    top5 = [w for w, _c in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]

    # per item tags = top3 words in that title by global frequency
    for it, ws in zip(items, title_words, strict=False):
        uniq = list(dict.fromkeys(ws))
        uniq.sort(key=lambda w: (-freq.get(w, 0), w))
        it.tags = uniq[:3]

    # scoring labels
    # Price leader
    priced = [(it.price or -1.0, idx) for idx, it in enumerate(items)]
    if priced:
        max_price, max_idx = max(priced, key=lambda x: x[0])
        if max_price > 0:
            items[max_idx].label = "Price Leader"

    for it in items:
        if it.reviews is not None and it.reviews < 50:
            it.label = "Gem" if it.label == "Normal" else it.label
        if it.reviews is not None and it.reviews > 500:
            it.label = "High Runner" if it.label == "Normal" else it.label

    # persist
    payload = {
        "query": query,
        "zip": zip_code,
        "top5_keywords": top5,
        "items": [asdict(it) for it in items],
    }
    (out_dir / "items.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return items
