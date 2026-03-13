import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class IdataConfig:
    email: str = ""
    password: str = ""
    offices: list[str] = field(default_factory=list)
    visa_type: str = "schengen"

    def __post_init__(self):
        self.email = os.getenv("IDATA_EMAIL", "")
        self.password = os.getenv("IDATA_PASSWORD", "")
        offices_str = os.getenv("IDATA_OFFICES", "istanbul-altunizade,bursa")
        self.offices = [o.strip() for o in offices_str.split(",") if o.strip()]
        self.visa_type = os.getenv("IDATA_VISA_TYPE", "schengen")


@dataclass
class PersonalInfo:
    full_name: str = ""
    passport_number: str = ""
    birth_date: str = ""
    phone_number: str = ""
    nationality: str = ""
    email: str = ""

    def __post_init__(self):
        self.full_name = os.getenv("FULL_NAME", "")
        self.passport_number = os.getenv("PASSPORT_NUMBER", "")
        self.birth_date = os.getenv("BIRTH_DATE", "")
        self.phone_number = os.getenv("PHONE_NUMBER", "")
        self.nationality = os.getenv("NATIONALITY", "Turkish")
        self.email = os.getenv("PERSONAL_EMAIL", os.getenv("IDATA_EMAIL", ""))


@dataclass
class TelegramConfig:
    bot_token: str = ""
    chat_id: str = ""

    def __post_init__(self):
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)


@dataclass
class CaptchaConfig:
    service: str = "2captcha"
    api_key: str = ""

    def __post_init__(self):
        self.service = os.getenv("CAPTCHA_SERVICE", "2captcha")
        self.api_key = os.getenv("CAPTCHA_API_KEY", "")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


@dataclass
class BotSettings:
    check_interval: int = 120
    headless: bool = True
    preferred_dates: list[str] = field(default_factory=list)
    max_retries: int = 3
    screenshot_on_error: bool = True

    def __post_init__(self):
        self.check_interval = int(os.getenv("CHECK_INTERVAL_SECONDS", "120"))
        self.headless = os.getenv("HEADLESS", "true").lower() == "true"
        dates_str = os.getenv("PREFERRED_DATES", "")
        self.preferred_dates = [d.strip() for d in dates_str.split(",") if d.strip()]
        self.max_retries = int(os.getenv("MAX_RETRIES", "3"))
        self.screenshot_on_error = os.getenv("SCREENSHOT_ON_ERROR", "true").lower() == "true"


# Office mapping: config name -> display name used on iDATA site
OFFICE_MAP = {
    "istanbul-altunizade": "Istanbul - Altunizade",
    "istanbul-gayrettepe": "Istanbul - Gayrettepe",
    "bursa": "Bursa",
    "ankara": "Ankara",
    "izmir": "Izmir",
    "antalya": "Antalya",
    "gaziantep": "Gaziantep",
    "edirne": "Edirne",
}

IDATA_BASE_URL = "https://ita-schengen.idata.com.tr"
IDATA_APPOINTMENT_URL = f"{IDATA_BASE_URL}/tr/appointment-form"


class Config:
    def __init__(self):
        self.idata = IdataConfig()
        self.personal = PersonalInfo()
        self.telegram = TelegramConfig()
        self.captcha = CaptchaConfig()
        self.bot = BotSettings()

    def validate(self) -> list[str]:
        errors = []
        if not self.idata.email:
            errors.append("IDATA_EMAIL gerekli")
        if not self.idata.password:
            errors.append("IDATA_PASSWORD gerekli")
        if not self.idata.offices:
            errors.append("IDATA_OFFICES gerekli (en az bir ofis)")
        if not self.personal.full_name:
            errors.append("FULL_NAME gerekli")
        if not self.personal.passport_number:
            errors.append("PASSPORT_NUMBER gerekli")
        if not self.personal.birth_date:
            errors.append("BIRTH_DATE gerekli")
        if not self.personal.phone_number:
            errors.append("PHONE_NUMBER gerekli")
        if not self.telegram.is_configured:
            errors.append("TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID gerekli")
        return errors
