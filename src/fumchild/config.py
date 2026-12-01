import json
from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_BOT_NAME = "ربات والد و فرزند دانشجویی"
DEFAULT_BOT_SHORT_DESCRIPTION = (
    "همتایابی دانشجویی؛ اتصال دانشجویان جدید به هم‌رشته‌های سال بالایی "
    "بر اساس دو رقم آخر شماره دانشجویی"
)
DEFAULT_BOT_DESCRIPTION = (
    "ربات همتایابی والد و فرزند دانشجویی 🎓\n\n"
    "• ثبت‌نام و تایید هویت با کارت دانشجویی\n"
    "• اتصال خودکار به نزدیک‌ترین دانشجوی سال بالایی هم‌رشته "
    "(مقایسه دایره‌ای دو رقم آخر شماره دانشجویی)\n"
    "• امکان داشتن تا ۳ والد و سرپرستی تا ۳ فرزند"
)


def _parse_int_list(value: object, *, field_name: str) -> list[int]:
    if value is None or value == "":
        return []
    if isinstance(value, int):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [int(item) for item in value]
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if not isinstance(parsed, list):
                raise ValueError(f"{field_name} JSON value must be a list")
            return [int(item) for item in parsed]
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    raise ValueError(f"Invalid {field_name} format: {value!r}")


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or `.env`."""

    bot_token: str = Field(..., min_length=1)
    admin_telegram_id: Annotated[list[int], NoDecode] = Field(default_factory=list)
    admin_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    database_url: str = "sqlite+aiosqlite:///./data/fumchild.db"

    bot_name: str = Field(default=DEFAULT_BOT_NAME, max_length=64)
    bot_short_description: str = Field(default=DEFAULT_BOT_SHORT_DESCRIPTION, max_length=120)
    bot_description: str = Field(default=DEFAULT_BOT_DESCRIPTION, max_length=512)
    sync_bot_profile: bool = True

    max_parents_per_student: int = Field(default=3, ge=1, le=3)
    max_children_per_student: int = Field(default=3, ge=1, le=3)
    min_student_id_length: int = Field(default=6, ge=4, le=32)
    max_student_id_length: int = Field(default=15, ge=4, le=32)

    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("admin_telegram_id", mode="before")
    @classmethod
    def _parse_admin_telegram_id(cls, value: object) -> list[int]:
        return _parse_int_list(value, field_name="ADMIN_TELEGRAM_ID")

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value: object) -> list[int]:
        return _parse_int_list(value, field_name="ADMIN_IDS")

    @model_validator(mode="after")
    def _merge_admin_ids(self) -> "Settings":
        merged = list(dict.fromkeys([*self.admin_telegram_id, *self.admin_ids]))
        self.admin_ids = merged
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
