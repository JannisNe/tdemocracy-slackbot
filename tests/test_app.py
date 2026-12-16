from pathlib import Path

import pytest

from tdemocracy_slackbot.app import run_once
from tdemocracy_slackbot.config import Settings
from tdemocracy_slackbot.slack import SlackNotifier


def settings():
    return Settings(
        slack_bot_token="x",
        slack_channel_id="C123456",
        overview_time="09:30",
        timezone="Europe/Amsterdam",
        tdemocracy_username="user",
        tdemocracy_password="password",
        tdemocracy_group_id="group",
    )


class FakeSlackClient:
    def __init__(self):
        self.calls = []

    def files_upload_v2(self, **kwargs):
        self.calls.append(("upload", kwargs))

    def chat_postMessage(self, **kwargs):
        self.calls.append(("message", kwargs))


def test_slack_notifier_uploads_pdf_then_posts_summary(tmp_path):
    client = FakeSlackClient()
    pdf_path = tmp_path / "overview.pdf"

    SlackNotifier(client, "C123456").send_summary("Daily overview", pdf_path)

    assert client.calls == [
        ("upload", {"channel": "C123456", "file": pdf_path}),
        ("message", {"channel": "C123456", "text": "Daily overview"}),
    ]


def test_run_once_sends_text_only_for_empty_batch(monkeypatch):
    sent = []

    class FakeNotifier:
        def send_summary(self, text, pdf_path):
            sent.append((text, pdf_path))

    monkeypatch.setattr(
        "tdemocracy_slackbot.app.listen_to_nuclear_stream", lambda **kwargs: iter(())
    )
    monkeypatch.setattr(
        "tdemocracy_slackbot.app.render_reports",
        lambda reports, output_path: 0,
    )

    assert run_once(settings(), FakeNotifier()) == 0
    assert sent == [("Daily overview: 0 unique objects.", None)]


def test_run_once_streams_reports_and_sends_pdf(monkeypatch):
    reports = iter(["first", "second"])
    sent = []
    listener_kwargs = {}

    class FakeNotifier:
        def send_summary(self, text, pdf_path):
            sent.append((text, pdf_path))
            assert isinstance(pdf_path, Path)

    monkeypatch.setattr(
        "tdemocracy_slackbot.app.listen_to_nuclear_stream",
        lambda **kwargs: listener_kwargs.update(kwargs) or reports,
    )

    def fake_render(received, output_path):
        assert received is reports
        output_path.write_bytes(b"pdf")
        return 2

    monkeypatch.setattr("tdemocracy_slackbot.app.render_reports", fake_render)

    assert run_once(settings(), FakeNotifier()) == 2
    assert sent[0][0] == "Daily overview: 2 unique objects."
    assert sent[0][1].name.endswith(".pdf")
    assert listener_kwargs["until_eos"] is True
    assert listener_kwargs["start_at"].name == "LATEST"
    assert listener_kwargs["settings"].group_id == "group"


def test_run_once_propagates_slack_errors(monkeypatch):
    monkeypatch.setattr(
        "tdemocracy_slackbot.app.listen_to_nuclear_stream", lambda **kwargs: iter(())
    )
    monkeypatch.setattr(
        "tdemocracy_slackbot.app.render_reports",
        lambda reports, output_path: 0,
    )

    class FailingNotifier:
        def send_summary(self, text, pdf_path):
            raise RuntimeError("Slack unavailable")

    with pytest.raises(RuntimeError, match="Slack unavailable"):
        run_once(settings(), FailingNotifier())


def test_run_once_keeps_failed_delivery_for_retry(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "tdemocracy_slackbot.app.listen_to_nuclear_stream", lambda **kwargs: iter(("report",))
    )
    monkeypatch.setattr(
        "tdemocracy_slackbot.app.render_reports",
        lambda reports, output_path: (
            output_path.write_bytes(b"pdf"),
            1,
        )[1],
    )

    class FailingNotifier:
        def send_summary(self, text, pdf_path):
            raise RuntimeError("Slack unavailable")

    with pytest.raises(RuntimeError, match="Slack unavailable"):
        run_once(settings(), FailingNotifier())

    pending = tmp_path / ".tdemocracy-slackbot-pending"
    assert (pending / "overview.pdf").exists()
    assert (pending / "manifest.json").exists()

    sent = []

    class WorkingNotifier:
        def send_summary(self, text, pdf_path):
            sent.append((text, pdf_path))

    monkeypatch.setattr(
        "tdemocracy_slackbot.app.listen_to_nuclear_stream",
        lambda **kwargs: pytest.fail("Kafka must not be read before pending delivery"),
    )
    assert run_once(settings(), WorkingNotifier()) == 1
    assert sent[0][0] == "Daily overview: 1 unique objects."
    assert not pending.exists()
