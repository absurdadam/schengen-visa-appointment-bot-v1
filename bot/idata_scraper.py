import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from bot.browser import BrowserManager
from bot.captcha_solver import CaptchaSolver
from bot.config import Config, IDATA_APPOINTMENT_URL, IDATA_BASE_URL, OFFICE_MAP

logger = logging.getLogger(__name__)


@dataclass
class AppointmentSlot:
    office: str
    date: str
    time: str = ""
    details: str = ""


class IdataScraper:
    """Interact with iDATA appointment system."""

    def __init__(self, config: Config, browser: BrowserManager, captcha: CaptchaSolver):
        self.config = config
        self.browser = browser
        self.captcha = captcha

    @property
    def page(self):
        return self.browser.page

    async def navigate_to_appointment(self):
        """Navigate to the iDATA appointment form page."""
        logger.info("iDATA randevu sayfasina gidiliyor: %s", IDATA_APPOINTMENT_URL)
        await self.page.goto(IDATA_APPOINTMENT_URL, wait_until="domcontentloaded", timeout=60000)

        # Handle Cloudflare challenge if present
        await self.browser.wait_for_cloudflare()

        # Wait for page to fully load
        await self.browser.human_delay(2000, 4000)
        logger.info("Sayfa yuklendi: %s", self.page.url)

    async def check_available_slots(self) -> list[AppointmentSlot]:
        """Check for available appointment slots across configured offices."""
        slots = []

        for office_key in self.config.idata.offices:
            office_name = OFFICE_MAP.get(office_key, office_key)
            logger.info("Ofis kontrol ediliyor: %s", office_name)

            try:
                office_slots = await self._check_office(office_key, office_name)
                slots.extend(office_slots)
            except Exception as e:
                logger.error("Ofis kontrol hatasi (%s): %s", office_name, e)

            # Delay between office checks
            await self.browser.human_delay(1000, 3000)

        return slots

    async def _check_office(self, office_key: str, office_name: str) -> list[AppointmentSlot]:
        """Check available slots for a specific office."""
        slots = []

        try:
            # Navigate fresh to appointment page for each office
            await self.navigate_to_appointment()

            # Step 1: Select the office/city from dropdown
            await self._select_office(office_key)
            await self.browser.human_delay(1000, 2000)

            # Step 2: Select visa type
            await self._select_visa_type()
            await self.browser.human_delay(1000, 2000)

            # Step 3: Check if date picker has available dates
            available_dates = await self._get_available_dates()

            for date_info in available_dates:
                # Filter by preferred dates if configured
                if self.config.bot.preferred_dates:
                    if not any(date_info.startswith(pref) for pref in self.config.bot.preferred_dates):
                        continue

                slots.append(AppointmentSlot(
                    office=office_name,
                    date=date_info,
                ))

            if slots:
                logger.info(
                    "%d musait randevu bulundu: %s",
                    len(slots), office_name
                )
            else:
                logger.info("Musait randevu yok: %s", office_name)

        except Exception as e:
            logger.error("Ofis kontrol hatasi (%s): %s", office_name, e)
            await self.browser.take_screenshot(f"error_{office_key}")

        return slots

    async def _select_office(self, office_key: str):
        """Select an office from the form dropdown."""
        office_name = OFFICE_MAP.get(office_key, office_key)

        # Try common dropdown selector patterns used by iDATA
        dropdown_selectors = [
            "select[name*='office']",
            "select[name*='center']",
            "select[name*='city']",
            "select[name*='location']",
            "#office",
            "#center",
            "#city",
            "[data-field='office']",
            "[data-field='center']",
        ]

        for selector in dropdown_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    await element.select_option(label=office_name)
                    logger.info("Ofis secildi: %s (selector: %s)", office_name, selector)
                    return
            except Exception:
                continue

        # Fallback: try clicking on text that matches office name
        try:
            await self.page.get_by_text(office_name, exact=False).first.click()
            logger.info("Ofis secildi (text match): %s", office_name)
            return
        except Exception:
            pass

        # Last resort: take screenshot for manual debugging
        await self.browser.take_screenshot(f"office_selection_failed_{office_key}")
        logger.warning(
            "Ofis secilemedi: %s. Selector'lar guncellenmeli! "
            "Ekran goruntusu screenshots/ klasorunde.",
            office_name
        )

    async def _select_visa_type(self):
        """Select the visa type (Schengen)."""
        visa_selectors = [
            "select[name*='visa']",
            "select[name*='type']",
            "select[name*='category']",
            "#visa_type",
            "#visaType",
            "#category",
        ]

        for selector in visa_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    # Try selecting by common Schengen-related labels
                    for label in ["Schengen", "Schengen Visa", "Schengen Vizesi", "C Tipi"]:
                        try:
                            await element.select_option(label=label)
                            logger.info("Vize tipi secildi: %s", label)
                            return
                        except Exception:
                            continue
            except Exception:
                continue

        logger.debug("Vize tipi dropdown bulunamadi veya secim gereksiz.")

    async def _get_available_dates(self) -> list[str]:
        """Extract available dates from the calendar/date picker."""
        available = []

        # Wait for calendar to load
        await self.browser.human_delay(1000, 2000)

        # Strategy 1: Look for date picker / calendar elements
        calendar_selectors = [
            ".datepicker",
            ".calendar",
            "[class*='calendar']",
            "[class*='datepicker']",
            "input[type='date']",
            "input[name*='date']",
            "input[name*='appointment']",
        ]

        for selector in calendar_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    # Click to open calendar
                    await element.click()
                    await self.browser.human_delay(500, 1000)

                    # Look for available (non-disabled) date cells
                    available_cells = await self.page.query_selector_all(
                        "td:not(.disabled):not(.off):not(.old):not(.new) a, "
                        "td.available a, "
                        "td[class*='available'], "
                        ".day:not(.disabled):not(.off)"
                    )

                    for cell in available_cells:
                        text = await cell.text_content()
                        if text and text.strip().isdigit():
                            available.append(text.strip())

                    if available:
                        logger.info("Takvimde musait gunler: %s", available)
                    break
            except Exception:
                continue

        # Strategy 2: Check for "no appointment" messages
        no_slot_indicators = [
            "uygun randevu bulunamamaktadir",
            "randevu bulunamadi",
            "no available",
            "no appointment",
            "musait randevu yok",
            "slot yok",
        ]

        page_text = (await self.page.text_content("body") or "").lower()
        for indicator in no_slot_indicators:
            if indicator in page_text:
                logger.info("Sayfa mesaji: randevu yok ('%s')", indicator)
                return []

        # Strategy 3: Look for specific date/time slot elements
        slot_selectors = [
            "[class*='slot']:not(.disabled):not(.unavailable)",
            "[class*='time']:not(.disabled):not(.unavailable)",
            ".appointment-slot.available",
            "button[class*='available']",
        ]

        for selector in slot_selectors:
            try:
                elements = await self.page.query_selector_all(selector)
                for el in elements:
                    text = await el.text_content()
                    if text and text.strip():
                        available.append(text.strip())
            except Exception:
                continue

        return available

    async def fill_and_book(self, slot: AppointmentSlot) -> bool:
        """Fill the appointment form and complete booking."""
        logger.info("Randevu aliniyor: %s - %s", slot.office, slot.date)

        try:
            # Fill personal information
            await self._fill_personal_info()
            await self.browser.human_delay(500, 1000)

            # Select the specific date
            await self._select_date(slot.date)
            await self.browser.human_delay(500, 1000)

            # Handle CAPTCHA if present
            captcha_solved = await self.captcha.detect_and_solve(self.page)
            if captcha_solved:
                logger.info("CAPTCHA cozuldu, devam ediliyor.")
                await self.browser.human_delay(1000, 2000)

            # Submit the form
            submitted = await self._submit_form()
            if not submitted:
                logger.error("Form gonderilemedi!")
                return False

            # Wait for confirmation
            await self.browser.human_delay(3000, 5000)

            # Check for success
            success = await self._check_booking_success()

            if success:
                logger.info("RANDEVU BASARIYLA ALINDI!")
                await self.browser.take_screenshot("booking_success")
                await self.browser.save_session()
            else:
                logger.warning("Randevu onay sayfasi dogrulanamadi.")
                await self.browser.take_screenshot("booking_uncertain")

            return success

        except Exception as e:
            logger.error("Randevu alma hatasi: %s", e)
            await self.browser.take_screenshot("booking_error")
            return False

    async def _fill_personal_info(self):
        """Fill in personal information fields."""
        personal = self.config.personal

        # Name field
        name_selectors = [
            "input[name*='name']", "input[name*='ad']",
            "#name", "#fullName", "#applicantName",
        ]
        await self._fill_field(name_selectors, personal.full_name, "isim")

        # Passport field
        passport_selectors = [
            "input[name*='passport']", "input[name*='pasaport']",
            "#passport", "#passportNumber",
        ]
        await self._fill_field(passport_selectors, personal.passport_number, "pasaport")

        # Birth date field
        date_selectors = [
            "input[name*='birth']", "input[name*='dogum']",
            "input[name*='date_of_birth']", "#birthDate", "#dateOfBirth",
        ]
        await self._fill_field(date_selectors, personal.birth_date, "dogum tarihi")

        # Phone field
        phone_selectors = [
            "input[name*='phone']", "input[name*='telefon']",
            "input[name*='tel']", "input[name*='mobile']",
            "#phone", "#phoneNumber",
        ]
        await self._fill_field(phone_selectors, personal.phone_number, "telefon")

        # Email field
        email_selectors = [
            "input[name*='email']", "input[name*='e-posta']",
            "input[type='email']", "#email",
        ]
        await self._fill_field(email_selectors, personal.email, "email")

        # Nationality
        nationality_selectors = [
            "select[name*='nationality']", "select[name*='uyruk']",
            "#nationality",
        ]
        for selector in nationality_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    for label in [personal.nationality, "Turkish", "Turk", "T.C."]:
                        try:
                            await element.select_option(label=label)
                            logger.info("Uyruk secildi: %s", label)
                            break
                        except Exception:
                            continue
                    break
            except Exception:
                continue

    async def _fill_field(self, selectors: list[str], value: str, field_name: str):
        """Try to fill a form field using multiple selector strategies."""
        if not value:
            return

        for selector in selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    await element.click()
                    await element.fill("")
                    await self.browser.human_type(selector, value)
                    logger.debug("Alan dolduruldu: %s", field_name)
                    return
            except Exception:
                continue

        logger.warning("Alan doldurulamadi: %s", field_name)

    async def _select_date(self, date: str):
        """Select a specific date from the calendar."""
        # Try clicking the date in the calendar
        try:
            # If date is just a day number, click it in the calendar
            if date.isdigit():
                day_selectors = [
                    f"td a:text-is('{date}')",
                    f"td:text-is('{date}')",
                    f".day:text-is('{date}')",
                    f"button:text-is('{date}')",
                ]
                for selector in day_selectors:
                    try:
                        await self.page.click(selector, timeout=3000)
                        logger.info("Tarih secildi: %s", date)
                        return
                    except Exception:
                        continue

            # If date is full format (YYYY-MM-DD)
            elif "-" in date:
                date_input = await self.page.query_selector("input[type='date']")
                if date_input:
                    await date_input.fill(date)
                    logger.info("Tarih girildi: %s", date)
                    return

        except Exception as e:
            logger.warning("Tarih secme hatasi: %s", e)

    async def _submit_form(self) -> bool:
        """Submit the appointment form."""
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:text-is('Randevu Al')",
            "button:text-is('Onayla')",
            "button:text-is('Submit')",
            "button:text-is('Confirm')",
            "button:text-is('Gonder')",
            "button:text-is('Gönder')",
            ".submit-btn",
            "#submitBtn",
            "#submit",
        ]

        for selector in submit_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element and await element.is_visible():
                    await element.click()
                    logger.info("Form gonderildi (selector: %s)", selector)
                    return True
            except Exception:
                continue

        logger.warning("Submit butonu bulunamadi!")
        await self.browser.take_screenshot("submit_not_found")
        return False

    async def _check_booking_success(self) -> bool:
        """Check if the booking was successful."""
        success_indicators = [
            "basarili",
            "onaylandi",
            "randevunuz",
            "appointment confirmed",
            "successfully",
            "confirmation",
            "tebrikler",
            "kayit",
        ]

        error_indicators = [
            "hata",
            "error",
            "basarisiz",
            "failed",
            "tekrar deneyin",
            "try again",
            "dolu",
            "full",
        ]

        await self.browser.human_delay(2000, 3000)
        page_text = (await self.page.text_content("body") or "").lower()

        for indicator in success_indicators:
            if indicator in page_text:
                logger.info("Basari gostergesi bulundu: '%s'", indicator)
                return True

        for indicator in error_indicators:
            if indicator in page_text:
                logger.warning("Hata gostergesi bulundu: '%s'", indicator)
                return False

        # Unknown state - assume uncertain
        logger.warning("Randevu durumu belirlenemedi. Ekran goruntusu aliniyor.")
        return False
