import logging
import time as time_module
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from slack_sdk import WebClient
from tdemocracy.listen import listen_to_nuclear_stream

from tdemocracy_slackbot.config import Settings, next_run, wait_seconds
from tdemocracy_slackbot.report import render_reports
from tdemocracy_slackbot.slack import SlackNotifier

LOGGER = logging.getLogger(__name__)


def run_once(settings: Settings, notifier: SlackNotifier) -> int:
    with TemporaryDirectory() as temporary_directory:
        pdf_path = Path(temporary_directory) / "overview.pdf"
        count = render_reports(
            listen_to_nuclear_stream(until_eos=True),
            pdf_path,
        )
        notifier.send_summary(
            f"Daily overview: {count} unique objects.",
            pdf_path if count else None,
        )
    return count


def run(settings: Settings | None = None) -> None:
    settings = settings or Settings()
    notifier = SlackNotifier(
        WebClient(token=settings.slack_bot_token.get_secret_value()),
        settings.slack_channel,
    )
    timezone = settings.zoneinfo

    while True:
        now = datetime.now(timezone)
        target = next_run(now, settings.overview_time, timezone)
        time_module.sleep(wait_seconds(now, target))
        try:
            run_once(settings, notifier)
        except Exception:
            LOGGER.exception("Daily overview failed")
