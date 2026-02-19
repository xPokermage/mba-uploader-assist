import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def run(image_path: str, title: str):
    # NOTE: This is a demo against a local test page that we will add next.
    # For now it shows the mechanics of file upload + fill + click.

    image_path = str(Path(image_path).resolve())

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()

        # Replace with your real target later
        await page.goto("https://the-internet.herokuapp.com/upload")

        await page.set_input_files("input#file-upload", image_path)
        await page.click("input#file-submit")

        await page.wait_for_timeout(1000)
        # There is no title field on this demo page; placeholder for pattern:
        # await page.fill('input[name="title"]', title)

        await browser.close()


if __name__ == "__main__":
    asyncio.run(run("./design.png", "Demo Title"))
