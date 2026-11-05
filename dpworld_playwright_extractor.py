from io import StringIO
import os
import sys
from pathlib import Path

import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError


if getattr(sys, "frozen", False):
    os.environ.setdefault(
        "PLAYWRIGHT_BROWSERS_PATH",
        str(Path(sys.executable).resolve().parent / "playwright-browsers"),
    )


def extract_dpworld_table(url):
    """
    Extract vessel schedule from DP World pages using Playwright.
    Works for DP_WORLD and FRASER_SURREY.
    """

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(ignore_https_errors=True)
            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=60000)
            page.wait_for_selector("table", timeout=15000)
            table_html = page.locator("table").first.evaluate(
                "element => element.outerHTML"
            )
            tables = pd.read_html(StringIO(table_html))
            if not tables or tables[0].empty:
                raise ValueError("DP World returned an empty vessel schedule table.")
            return tables[0]
        except TimeoutError as exc:
            raise TimeoutError(
                f"No vessel schedule table appeared at {url} within the wait period."
            ) from exc
        finally:
            browser.close()


if __name__ == "__main__":

    df = extract_dpworld_table(
        "https://ecms.dpworld.ca/VesselSchedule.aspx"
    )

    print(df.head())
    print(f"\nRows: {len(df)}")
