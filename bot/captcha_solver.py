import asyncio
import logging

from twocaptcha import TwoCaptcha

from bot.config import CaptchaConfig

logger = logging.getLogger(__name__)


class CaptchaSolver:
    """Solve CAPTCHAs using 2Captcha or CapSolver API."""

    def __init__(self, config: CaptchaConfig):
        self.config = config
        self._solver = None

        if config.is_configured and config.service == "2captcha":
            self._solver = TwoCaptcha(config.api_key)
            logger.info("2Captcha servisi yapilandirildi.")

    async def solve_turnstile(self, sitekey: str, page_url: str) -> str | None:
        """Solve Cloudflare Turnstile CAPTCHA."""
        if not self._solver:
            logger.warning("CAPTCHA servisi yapilandirilmamis!")
            return None

        logger.info("Turnstile CAPTCHA cozuluyor... (sitekey: %s)", sitekey[:20])
        try:
            result = await asyncio.to_thread(
                self._solver.turnstile,
                sitekey=sitekey,
                url=page_url,
            )
            token = result.get("code", "")
            logger.info("Turnstile CAPTCHA cozuldu!")
            return token
        except Exception as e:
            logger.error("Turnstile CAPTCHA cozulemedi: %s", e)
            return None

    async def solve_recaptcha_v2(self, sitekey: str, page_url: str) -> str | None:
        """Solve reCAPTCHA v2."""
        if not self._solver:
            logger.warning("CAPTCHA servisi yapilandirilmamis!")
            return None

        logger.info("reCAPTCHA v2 cozuluyor...")
        try:
            result = await asyncio.to_thread(
                self._solver.recaptcha,
                sitekey=sitekey,
                url=page_url,
            )
            token = result.get("code", "")
            logger.info("reCAPTCHA v2 cozuldu!")
            return token
        except Exception as e:
            logger.error("reCAPTCHA v2 cozulemedi: %s", e)
            return None

    async def detect_and_solve(self, page) -> bool:
        """Detect CAPTCHA type on page and solve it."""
        if not self._solver:
            return False

        page_url = page.url

        # Check for Cloudflare Turnstile
        turnstile = await page.query_selector(
            "iframe[src*='challenges.cloudflare.com']"
        )
        if turnstile:
            sitekey = await self._extract_turnstile_sitekey(page)
            if sitekey:
                token = await self.solve_turnstile(sitekey, page_url)
                if token:
                    await self._inject_turnstile_token(page, token)
                    return True

        # Check for reCAPTCHA v2
        recaptcha = await page.query_selector("iframe[src*='google.com/recaptcha']")
        if recaptcha:
            sitekey = await self._extract_recaptcha_sitekey(page)
            if sitekey:
                token = await self.solve_recaptcha_v2(sitekey, page_url)
                if token:
                    await self._inject_recaptcha_token(page, token)
                    return True

        logger.debug("Sayfada CAPTCHA tespit edilmedi.")
        return False

    async def _extract_turnstile_sitekey(self, page) -> str | None:
        """Extract Turnstile sitekey from the page."""
        try:
            sitekey = await page.evaluate("""
                () => {
                    const el = document.querySelector('[data-sitekey]');
                    if (el) return el.getAttribute('data-sitekey');
                    const script = document.querySelector('script[src*="turnstile"]');
                    if (script) {
                        const match = document.body.innerHTML.match(/sitekey['":\\s]+['"]([^'"]+)['"]/);
                        return match ? match[1] : null;
                    }
                    return null;
                }
            """)
            return sitekey
        except Exception:
            return None

    async def _extract_recaptcha_sitekey(self, page) -> str | None:
        """Extract reCAPTCHA sitekey from the page."""
        try:
            sitekey = await page.evaluate("""
                () => {
                    const el = document.querySelector('.g-recaptcha[data-sitekey]');
                    if (el) return el.getAttribute('data-sitekey');
                    const iframe = document.querySelector('iframe[src*="recaptcha"]');
                    if (iframe) {
                        const match = iframe.src.match(/k=([^&]+)/);
                        return match ? match[1] : null;
                    }
                    return null;
                }
            """)
            return sitekey
        except Exception:
            return None

    async def _inject_turnstile_token(self, page, token: str):
        """Inject solved Turnstile token into the page."""
        await page.evaluate(f"""
            (token) => {{
                const input = document.querySelector('[name="cf-turnstile-response"]');
                if (input) input.value = token;
                const callback = window.turnstileCallback || window.__cfTurnstileCallback;
                if (callback) callback(token);
            }}
        """, token)

    async def _inject_recaptcha_token(self, page, token: str):
        """Inject solved reCAPTCHA token into the page."""
        await page.evaluate(f"""
            (token) => {{
                document.getElementById('g-recaptcha-response').innerHTML = token;
                if (typeof ___grecaptcha_cfg !== 'undefined') {{
                    Object.entries(___grecaptcha_cfg.clients).forEach(([k, v]) => {{
                        if (v.callback) v.callback(token);
                    }});
                }}
            }}
        """, token)
