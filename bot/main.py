#!/usr/bin/env python3
"""
iDATA Italia Vize Randevu Botu
Otomatik randevu kontrolü ve alma.
"""

import asyncio
import logging
import signal
import sys
from datetime import datetime

from bot.browser import BrowserManager
from bot.captcha_solver import CaptchaSolver
from bot.config import Config, OFFICE_MAP
from bot.idata_scraper import IdataScraper
from bot.notifier import TelegramNotifier

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("idata-bot")


class VisaAppointmentBot:
    """Main bot that orchestrates checking and booking."""

    def __init__(self):
        self.config = Config()
        self.notifier = TelegramNotifier(self.config.telegram)
        self.captcha = CaptchaSolver(self.config.captcha)
        self.browser: BrowserManager | None = None
        self.scraper: IdataScraper | None = None
        self._running = False
        self._check_count = 0
        self._booked = False

    async def start(self):
        """Start the bot."""
        # Validate config
        errors = self.config.validate()
        if errors:
            for err in errors:
                logger.error("Konfigurasyon hatasi: %s", err)
            print("\n❌ Konfigurasyon hatalari:")
            for err in errors:
                print(f"  - {err}")
            print("\n.env dosyanizi kontrol edin. Ornek: .env.example")
            sys.exit(1)

        self._running = True
        offices = [OFFICE_MAP.get(o, o) for o in self.config.idata.offices]
        interval = self.config.bot.check_interval

        logger.info("=" * 50)
        logger.info("iDATA Vize Randevu Botu baslatiliyor...")
        logger.info("Ofisler: %s", ", ".join(offices))
        logger.info("Kontrol araligi: %d saniye", interval)
        logger.info("Headless: %s", self.config.bot.headless)
        if self.config.bot.preferred_dates:
            logger.info("Tercih edilen tarihler: %s", ", ".join(self.config.bot.preferred_dates))
        logger.info("=" * 50)

        # Notify via Telegram
        await self.notifier.notify_started(offices, interval)

        # Main loop
        retry_count = 0
        max_consecutive_errors = 5

        while self._running and not self._booked:
            try:
                await self._run_check_cycle()
                retry_count = 0  # Reset on success

                if not self._booked:
                    logger.info(
                        "Sonraki kontrol %d saniye sonra... (Toplam kontrol: %d)",
                        interval, self._check_count
                    )
                    await asyncio.sleep(interval)

            except KeyboardInterrupt:
                logger.info("Kullanici tarafindan durduruldu.")
                break
            except Exception as e:
                retry_count += 1
                logger.error("Beklenmeyen hata (%d/%d): %s", retry_count, max_consecutive_errors, e)

                if retry_count >= max_consecutive_errors:
                    msg = f"Ardisik {max_consecutive_errors} hata! Bot duraklatiliyor (5 dk)."
                    logger.error(msg)
                    await self.notifier.notify_error(msg)
                    await asyncio.sleep(300)
                    retry_count = 0
                else:
                    # Exponential backoff
                    wait = min(30, 2 ** retry_count)
                    logger.info("Tekrar deneniyor (%d saniye sonra)...", wait)
                    await asyncio.sleep(wait)

        if self._booked:
            logger.info("Randevu alindi! Bot durduruluyor.")
        else:
            logger.info("Bot durduruldu.")

    async def _run_check_cycle(self):
        """Run a single check cycle with browser lifecycle."""
        self._check_count += 1
        logger.info("--- Kontrol #%d basladi ---", self._check_count)

        async with BrowserManager(headless=self.config.bot.headless) as browser:
            self.browser = browser
            self.scraper = IdataScraper(self.config, browser, self.captcha)

            # Check for available slots
            slots = await self.scraper.check_available_slots()

            if not slots:
                logger.info("Musait randevu bulunamadi.")
                return

            # Found slots! Try to book
            logger.info("%d musait randevu bulundu!", len(slots))

            for slot in slots:
                await self.notifier.notify_slot_found(slot.office, slot.date, slot.details)

                # Attempt to book
                success = await self.scraper.fill_and_book(slot)

                if success:
                    self._booked = True
                    screenshot = await browser.take_screenshot("final_success")
                    await self.notifier.notify_booking_success(slot.office, slot.date)
                    if screenshot:
                        await self.notifier.send_photo(screenshot, "Randevu onay ekrani")
                    return
                else:
                    screenshot = await browser.take_screenshot(f"failed_{slot.office}")
                    await self.notifier.notify_booking_failed(slot.office, "Form gonderilemedi veya slot doldu.")
                    if screenshot and self.config.bot.screenshot_on_error:
                        await self.notifier.send_photo(screenshot, "Hata ekrani")

            logger.warning("Hicbir slot icin randevu alinamadi.")

    def stop(self):
        """Stop the bot gracefully."""
        logger.info("Bot durduruluyor...")
        self._running = False


async def main():
    bot = VisaAppointmentBot()

    # Handle shutdown signals
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, bot.stop)

    await bot.start()


if __name__ == "__main__":
    asyncio.run(main())
