import asyncio
import logging
import os
from pathlib import Path

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from playwright_stealth import stealth_async

logger = logging.getLogger(__name__)

# Persistent storage for cookies/sessions
STORAGE_DIR = Path(__file__).parent.parent / ".browser_data"
STORAGE_STATE_FILE = STORAGE_DIR / "storage_state.json"
SCREENSHOTS_DIR = Path(__file__).parent.parent / "screenshots"


class BrowserManager:
    """Playwright browser with stealth mode for Cloudflare bypass."""

    def __init__(self, headless: bool = True):
        self.headless = headless
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self.page: Page | None = None

        STORAGE_DIR.mkdir(exist_ok=True)
        SCREENSHOTS_DIR.mkdir(exist_ok=True)

    async def start(self) -> Page:
        """Launch browser and return a stealth page."""
        self._playwright = await async_playwright().start()

        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-infobars",
                "--window-size=1920,1080",
                "--disable-extensions",
            ],
        )

        # Load saved session if exists
        storage_state = None
        if STORAGE_STATE_FILE.exists():
            storage_state = str(STORAGE_STATE_FILE)
            logger.info("Kaydedilmis oturum yukleniyor...")

        self._context = await self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            locale="tr-TR",
            timezone_id="Europe/Istanbul",
            storage_state=storage_state,
            java_script_enabled=True,
            has_touch=False,
            is_mobile=False,
            color_scheme="light",
        )

        # Set extra headers to look more human
        await self._context.set_extra_http_headers({
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "sec-ch-ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
        })

        self.page = await self._context.new_page()

        # Apply stealth patches
        await stealth_async(self.page)

        logger.info("Tarayici baslatildi (headless=%s)", self.headless)
        return self.page

    async def save_session(self):
        """Save browser cookies/storage for reuse."""
        if self._context:
            await self._context.storage_state(path=str(STORAGE_STATE_FILE))
            logger.info("Oturum kaydedildi: %s", STORAGE_STATE_FILE)

    async def take_screenshot(self, name: str = "screenshot") -> str:
        """Take a screenshot and return the file path."""
        if not self.page:
            return ""
        path = str(SCREENSHOTS_DIR / f"{name}.png")
        await self.page.screenshot(path=path, full_page=True)
        logger.info("Ekran goruntusu: %s", path)
        return path

    async def wait_for_cloudflare(self, timeout: int = 30000):
        """Wait for Cloudflare challenge to resolve."""
        if not self.page:
            return

        try:
            # Check if Cloudflare challenge page is present
            cf_selectors = [
                "#challenge-running",
                "#challenge-stage",
                ".cf-browser-verification",
                "iframe[src*='challenges.cloudflare.com']",
            ]

            for selector in cf_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    logger.info("Cloudflare challenge tespit edildi, bekleniyor...")
                    # Wait for challenge to disappear
                    await self.page.wait_for_selector(
                        selector, state="hidden", timeout=timeout
                    )
                    # Extra wait for page to load after challenge
                    await asyncio.sleep(3)
                    logger.info("Cloudflare challenge gecildi!")
                    return

            logger.debug("Cloudflare challenge bulunamadi, devam ediliyor.")
        except Exception as e:
            logger.warning("Cloudflare bekleme hatasi: %s", e)

    async def human_delay(self, min_ms: int = 500, max_ms: int = 2000):
        """Random delay to mimic human behavior."""
        import random
        delay = random.randint(min_ms, max_ms) / 1000
        await asyncio.sleep(delay)

    async def human_type(self, selector: str, text: str):
        """Type text with human-like delays between keystrokes."""
        import random
        if not self.page:
            return
        await self.page.click(selector)
        await asyncio.sleep(0.2)
        for char in text:
            await self.page.keyboard.press(char)
            await asyncio.sleep(random.uniform(0.05, 0.15))

    async def close(self):
        """Clean shutdown."""
        try:
            if self._context:
                await self.save_session()
                await self._context.close()
            if self._browser:
                await self._browser.close()
            if self._playwright:
                await self._playwright.stop()
            logger.info("Tarayici kapatildi.")
        except Exception as e:
            logger.warning("Tarayici kapatma hatasi: %s", e)

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.close()
