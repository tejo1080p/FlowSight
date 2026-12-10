"""Screenshots of each main page at 1440x900 and 390x844, dark and light, into docs/screenshots/.

Usage: python -m scripts.screenshots [base_url] [--only name1,name2]
"""

import pathlib
import sys

from playwright.sync_api import Page, sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:8000")
ONLY = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)
OUT = pathlib.Path("docs/screenshots")
SIZES = {"desktop": (1440, 900), "mobile": (390, 844)}
PAGES = {"home": "/", "ask": "/ask", "kpis": "/kpis", "risk": "/risk", "reports": "/reports"}


def prepare(page: Page, name: str) -> None:
    if name == "ask":
        page.locator("button.row-link", has_text="Which suppliers caused the most late shipments in Q3 2026?").first.click()
        page.wait_for_selector("text=Answer ready", timeout=60_000)
        page.wait_for_timeout(800)
    elif name in ("kpis", "risk"):
        page.wait_for_selector(".figure .big", timeout=60_000)
        page.wait_for_timeout(2500 if name == "risk" else 1500)
    elif name == "reports":
        page.wait_for_timeout(3000)
    else:
        page.wait_for_timeout(1200)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for theme in ("light", "dark"):
            for size, (w, h) in SIZES.items():
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(BASE + "/", wait_until="networkidle")
                page.wait_for_timeout(800)
                if theme == "dark":  # theme is remembered per browser in app.storage.user
                    page.get_by_label("Switch between light and dark theme").click()
                    page.wait_for_timeout(500)
                for name, path in PAGES.items():
                    if ONLY and name not in ONLY:
                        continue
                    page.goto(BASE + path, wait_until="networkidle")
                    prepare(page, name)
                    file = OUT / f"{name}-{size}-{theme}.png"
                    page.screenshot(path=str(file), full_page=(size == "desktop" and name in ("risk", "kpis", "ask")))
                    print("saved", file)
                ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
