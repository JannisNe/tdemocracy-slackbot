from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from pydantic import SecretStr, ValidationError

from tdemocracy_slackbot.config import Settings, next_run, wait_seconds


def test_settings_load_environment_values(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "x")
    monkeypatch.setenv("SLACK_CHANNEL", "#alerts")
    monkeypatch.setenv("OVERVIEW_TIME", "09:30")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")

    settings = Settings()

    assert settings.slack_bot_token == SecretStr("x")
    assert settings.slack_channel == "#alerts"
    assert settings.overview_time == time(9, 30)
    assert settings.timezone == "Europe/Amsterdam"


def test_settings_reject_missing_token(monkeypatch):
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.setenv("SLACK_CHANNEL", "#alerts")
    monkeypatch.setenv("OVERVIEW_TIME", "09:30")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")

    with pytest.raises(ValidationError):
        Settings()


def test_settings_reject_invalid_time(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "x")
    monkeypatch.setenv("SLACK_CHANNEL", "#alerts")
    monkeypatch.setenv("OVERVIEW_TIME", "not-a-time")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")

    with pytest.raises(ValidationError):
        Settings()


def test_next_run_returns_today_before_posting_time():
    timezone = ZoneInfo("Europe/Amsterdam")
    now = datetime(2026, 12, 16, 8, 0, tzinfo=timezone)

    assert next_run(now, time(9, 30), timezone) == datetime(
        2026, 12, 16, 9, 30, tzinfo=timezone
    )


def test_next_run_returns_tomorrow_after_posting_time():
    timezone = ZoneInfo("Europe/Amsterdam")
    now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone)

    assert next_run(now, time(9, 30), timezone) == datetime(
        2026, 12, 17, 9, 30, tzinfo=timezone
    )


def test_wait_seconds_is_never_negative():
    timezone = ZoneInfo("Europe/Amsterdam")
    now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone)

    assert wait_seconds(now, datetime(2026, 12, 16, 9, 30, tzinfo=timezone)) == 0
    assert wait_seconds(now, datetime(2026, 12, 16, 10, 1, tzinfo=timezone)) == 60
