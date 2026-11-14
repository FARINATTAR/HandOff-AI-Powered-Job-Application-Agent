"""Browser agent module using Playwright for browser lifecycle and page navigation."""

import os
import sys
from typing import Optional
from dotenv import load_dotenv
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

load_dotenv()


class BrowserAgent:
    """Manages Playwright browser lifecycle, page navigation, and visual capture."""

    def __init__(self, headless: Optional[bool] = None, timeout_ms: int = 30000):
        env_headless = os.getenv("HEADLESS_BROWSER", "false").lower() == "true"
        self.headless = env_headless if headless is None else headless
        self.timeout_ms = timeout_ms
        self._playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    def start(self) -> None:
        """Start Playwright and launch the Chromium browser."""
        self._playwright = sync_playwright().start()
        self.browser = self._playwright.chromium.launch(
            headless=self.headless,
            slow_mo=50 if not self.headless else 0,
        )
        self.context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        self.page = self.context.new_page()
        self.page.set_default_timeout(self.timeout_ms)

    def navigate(self, url: str) -> str:
        """Navigate to a target URL, wait for load, and return the page title."""
        if not self.page:
            self.start()

        assert self.page is not None
        print(f"[browser] Opening URL: {url}")
        self.page.goto(url, wait_until="domcontentloaded")
        try:
            self.page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            # Some sites keep long-polling; domcontentloaded is sufficient
            pass

        title = self.page.title()
        print(f"[browser] Page loaded: {title}")
        return title

    def capture_screenshot(self, output_path: str = "debug_screenshot.png") -> str:
        """Capture and save a full-page or viewport screenshot."""
        if not self.page:
            raise RuntimeError("Browser page not initialized. Call navigate() first.")

        self.page.screenshot(path=output_path, full_page=False)
        print(f"[browser] Screenshot saved to: {output_path}")
        return output_path

    def close(self) -> None:
        """Clean up and close browser resources."""
        if self.page:
            self.page.close()
            self.page = None
        if self.context:
            self.context.close()
            self.context = None
        if self.browser:
            self.browser.close()
            self.browser = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None
        print("[browser] Browser session closed.")

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def run_quick_check(target_url: str) -> None:
    """Run a quick navigation test from CLI."""
    agent = BrowserAgent(headless=False)
    try:
        agent.start()
        title = agent.navigate(target_url)
        print(f"[check] Verified title: {title}")
        agent.capture_screenshot("debug_screenshot.png")
    finally:
        agent.close()


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "https://httpbin.org/forms/post"
    run_quick_check(url)

