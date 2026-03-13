import asyncio
import logging
from datetime import datetime

import aiohttp

from bot.config import TelegramConfig

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Send notifications via Telegram Bot API."""

    def __init__(self, config: TelegramConfig):
        self.config = config
        self._base_url = f"https://api.telegram.org/bot{config.bot_token}"

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """Send a text message to the configured chat."""
        if not self.config.is_configured:
            logger.warning("Telegram yapilandirilmamis, mesaj gonderilemiyor.")
            return False

        url = f"{self._base_url}/sendMessage"
        payload = {
            "chat_id": self.config.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        logger.info("Telegram mesaji gonderildi.")
                        return True
                    else:
                        body = await resp.text()
                        logger.error("Telegram hatasi: %s - %s", resp.status, body)
                        return False
        except Exception as e:
            logger.error("Telegram mesaj gonderme hatasi: %s", e)
            return False

    async def send_photo(self, photo_path: str, caption: str = "") -> bool:
        """Send a photo (screenshot) to the chat."""
        if not self.config.is_configured:
            return False

        url = f"{self._base_url}/sendPhoto"
        try:
            data = aiohttp.FormData()
            data.add_field("chat_id", self.config.chat_id)
            if caption:
                data.add_field("caption", caption[:1024])
                data.add_field("parse_mode", "HTML")
            data.add_field(
                "photo",
                open(photo_path, "rb"),
                filename="screenshot.png",
                content_type="image/png",
            )

            async with aiohttp.ClientSession() as session:
                async with session.post(url, data=data, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status == 200:
                        logger.info("Telegram foto gonderildi.")
                        return True
                    else:
                        logger.error("Telegram foto hatasi: %s", resp.status)
                        return False
        except Exception as e:
            logger.error("Telegram foto gonderme hatasi: %s", e)
            return False

    async def notify_slot_found(self, office: str, date: str, details: str = ""):
        """Notify that an available slot was found."""
        now = datetime.now().strftime("%H:%M:%S")
        text = (
            f"🎉 <b>RANDEVU BULUNDU!</b>\n\n"
            f"📍 <b>Ofis:</b> {office}\n"
            f"📅 <b>Tarih:</b> {date}\n"
            f"⏰ <b>Saat:</b> {now}\n"
        )
        if details:
            text += f"\n📋 <b>Detay:</b> {details}\n"
        text += "\n⚡ Otomatik randevu alma baslatiliyor..."
        await self.send_message(text)

    async def notify_booking_success(self, office: str, date: str, confirmation: str = ""):
        """Notify successful booking."""
        text = (
            f"✅ <b>RANDEVU ALINDI!</b>\n\n"
            f"📍 <b>Ofis:</b> {office}\n"
            f"📅 <b>Tarih:</b> {date}\n"
        )
        if confirmation:
            text += f"🔖 <b>Onay:</b> {confirmation}\n"
        text += (
            f"\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"\n⚠️ Randevunuzu iptal etmemeye dikkat edin!"
        )
        await self.send_message(text)

    async def notify_booking_failed(self, office: str, error: str):
        """Notify booking failure."""
        text = (
            f"❌ <b>RANDEVU ALINAMADI</b>\n\n"
            f"📍 <b>Ofis:</b> {office}\n"
            f"🚫 <b>Hata:</b> {error}\n"
            f"⏰ {datetime.now().strftime('%H:%M:%S')}\n"
            f"\n🔄 Tekrar denenecek..."
        )
        await self.send_message(text)

    async def notify_status(self, message: str):
        """Send a status update."""
        now = datetime.now().strftime("%H:%M:%S")
        text = f"ℹ️ <b>Durum</b> [{now}]\n\n{message}"
        await self.send_message(text)

    async def notify_error(self, error: str, screenshot_path: str = ""):
        """Send an error notification, optionally with screenshot."""
        now = datetime.now().strftime("%H:%M:%S")
        text = (
            f"⚠️ <b>HATA</b> [{now}]\n\n"
            f"{error}"
        )
        await self.send_message(text)
        if screenshot_path:
            await self.send_photo(screenshot_path, "Hata ekran goruntusu")

    async def notify_started(self, offices: list[str], interval: int):
        """Notify that the bot has started."""
        offices_str = ", ".join(offices)
        text = (
            f"🤖 <b>Bot Baslatildi</b>\n\n"
            f"📍 <b>Ofisler:</b> {offices_str}\n"
            f"⏱ <b>Kontrol araligi:</b> {interval} saniye\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        await self.send_message(text)
