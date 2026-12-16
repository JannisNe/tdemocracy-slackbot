from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    slack_bot_token: SecretStr
    slack_channel: str
    overview_time: time
    timezone: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @property
    def zoneinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


def next_run(now: datetime, overview_time: time, timezone: ZoneInfo) -> datetime:
    local_now = now.astimezone(timezone)
    target = datetime.combine(local_now.date(), overview_time, tzinfo=timezone)
    if local_now >= target:
        target += timedelta(days=1)
    return target


def wait_seconds(now: datetime, target: datetime) -> float:
    return max(0.0, (target - now).total_seconds())
