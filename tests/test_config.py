from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from pydantic import SecretStr, ValidationError

from tdemocracy_slackbot.config import Settings, next_run, wait_seconds


def test_settings_load_environment_values(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "x")
    monkeypatch.setenv("SLACK_CHANNEL_ID", "C123456")
    monkeypatch.setenv("OVERVIEW_TIME", "09:30")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")
    monkeypatch.setenv("TDEMOCRACY_USERNAME", "user")
    monkeypatch.setenv("TDEMOCRACY_PASSWORD", "password")
    monkeypatch.setenv("TDEMOCRACY_GROUP_ID", "tdemocracy-slackbot")

    settings = Settings()

    assert settings.slack_bot_token == SecretStr("x")
    assert settings.slack_channel_id == "C123456"
    assert settings.overview_time == time(9, 30)
    assert settings.timezone == "Europe/Amsterdam"
    assert settings.tdemocracy_username == "user"
    assert settings.tdemocracy_group_id == "tdemocracy-slackbot"


def test_settings_reject_missing_token(monkeypatch):
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.setenv("SLACK_CHANNEL_ID", "C123456")
    monkeypatch.setenv("OVERVIEW_TIME", "09:30")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")
    monkeypatch.setenv("TDEMOCRACY_USERNAME", "user")
    monkeypatch.setenv("TDEMOCRACY_PASSWORD", "password")
    monkeypatch.setenv("TDEMOCRACY_GROUP_ID", "tdemocracy-slackbot")

    with pytest.raises(ValidationError):
        Settings()


def test_settings_reject_invalid_time(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "x")
    monkeypatch.setenv("SLACK_CHANNEL_ID", "C123456")
    monkeypatch.setenv("OVERVIEW_TIME", "not-a-time")
    monkeypatch.setenv("TIMEZONE", "Europe/Amsterdam")
    monkeypatch.setenv("TDEMOCRACY_USERNAME", "user")
    monkeypatch.setenv("TDEMOCRACY_PASSWORD", "password")
    monkeypatch.setenv("TDEMOCRACY_GROUP_ID", "tdemocracy-slackbot")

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


def test_wait_seconds_uses_elapsed_time_across_dst_transition():
    timezone = ZoneInfo("Europe/Amsterdam")
    now = datetime(2026, 10, 24, 9, 30, tzinfo=timezone)
    target = datetime(2026, 10, 25, 9, 30, tzinfo=timezone)

    assert wait_seconds(now, target) == 25 * 60 * 60


def test_settings_reject_channel_names_and_blank_values():
    values = {
        "slack_bot_token": "x",
        "slack_channel_id": "#alerts",
        "overview_time": "09:30",
        "timezone": "Europe/Amsterdam",
        "tdemocracy_username": "user",
        "tdemocracy_password": "password",
        "tdemocracy_group_id": "group",
    }

    with pytest.raises(ValidationError):
        Settings(**values)

    values["slack_channel_id"] = "C123456"
    values["slack_bot_token"] = ""
    with pytest.raises(ValidationError):
        Settings(**values)


def test_settings_rejects_non_hh_mm_time():
    values = {
        "slack_bot_token": "x",
        "slack_channel_id": "C123456",
        "overview_time": "09:30Z",
        "timezone": "Europe/Amsterdam",
        "tdemocracy_username": "user",
        "tdemocracy_password": "password",
        "tdemocracy_group_id": "group",
    }

    with pytest.raises(ValidationError):
        Settings(**values)
