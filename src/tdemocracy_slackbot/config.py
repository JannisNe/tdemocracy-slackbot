import re
from datetime import datetime, time, timedelta, timezone as utc
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    logging_level: str = "INFO"
    slack_bot_token: str
    slack_channel_id: str
    slack_bot_token: SecretStr
    slack_channel_id: str
    overview_time: time
    timezone: str
    max_n: int = 100
    tdemocracy_username: str
    tdemocracy_password: SecretStr
    tdemocracy_topic: str = "Ampel-TDEmocracy.nucelar-stream-dev"
    tdemocracy_group_id: str
    pending_dir: Path = Path(".tdemocracy-slackbot-pending")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("slack_bot_token", "tdemocracy_password")
    @classmethod
    def validate_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("must not be blank")
        return value

    @field_validator(
        "slack_channel_id",
        "tdemocracy_username",
        "tdemocracy_group_id",
        "tdemocracy_topic",
    )
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("slack_channel_id")
    @classmethod
    def validate_channel_id(cls, value: str) -> str:
        if not re.fullmatch(r"[CDG][A-Z0-9]+", value):
            raise ValueError("must be a Slack channel ID")
        return value

    @field_validator("overview_time", mode="before")
    @classmethod
    def validate_overview_time(cls, value: object) -> object:
        if isinstance(value, str) and not re.fullmatch(r"\d{2}:\d{2}", value):
            raise ValueError("must use HH:MM")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @property
    def zoneinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def tdemocracy_settings(self):
        from tdemocracy.settings import Settings as TdemocracySettings

        return TdemocracySettings(
            username=self.tdemocracy_username,
            password=self.tdemocracy_password,
            topic=self.tdemocracy_topic,
            group_id=self.tdemocracy_group_id,
        )


def next_run(now: datetime, overview_time: time, timezone: ZoneInfo) -> datetime:
    local_now = now.astimezone(timezone)
    target = datetime.combine(local_now.date(), overview_time, tzinfo=timezone)
    if local_now >= target:
        target += timedelta(days=1)
    return target


def wait_seconds(now: datetime, target: datetime) -> float:
    return max(
        0.0,
        (target.astimezone(utc.utc) - now.astimezone(utc.utc)).total_seconds(),
    )
