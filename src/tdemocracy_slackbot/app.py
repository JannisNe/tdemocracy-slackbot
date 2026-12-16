import logging
import json
import time as time_module
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from hop.io import StartPosition
from slack_sdk import WebClient
from tdemocracy.listen import listen_to_nuclear_stream

from tdemocracy_slackbot.config import Settings, wait_seconds
from tdemocracy_slackbot.report import render_reports
from tdemocracy_slackbot.slack import SlackNotifier

LOGGER = logging.getLogger(__name__)


def run_once(settings: Settings, notifier: SlackNotifier) -> int:
    pending_dir = settings.pending_dir
    pending_pdf = pending_dir / "overview.pdf"
    pending_manifest = pending_dir / "manifest.json"

    if pending_manifest.exists():
        count = json.loads(pending_manifest.read_text())["count"]
        notifier.send_summary(f"Daily overview: {count} unique objects.", pending_pdf)
        _clear_pending(pending_dir, pending_pdf, pending_manifest)
        return count

    with TemporaryDirectory() as temporary_directory:
        pdf_path = Path(temporary_directory) / "overview.pdf"
        reports = list(
            listen_to_nuclear_stream(
                start_at=StartPosition.LATEST,
                until_eos=True,
                settings=settings.tdemocracy_settings,
            )
        )
        count = render_reports(
            reports,
            pdf_path,
        )
        if count:
            pending_dir.mkdir(parents=True, exist_ok=True)
            pending_pdf.write_bytes(pdf_path.read_bytes())
            pending_manifest.write_text(json.dumps({"count": count}))
            notifier.send_summary(
                f"Daily overview: {count} unique objects.",
                pending_pdf,
            )
            _clear_pending(pending_dir, pending_pdf, pending_manifest)
        else:
            notifier.send_summary("Daily overview: 0 unique objects.", None)
    return count


def _clear_pending(
    pending_dir: Path, pending_pdf: Path, pending_manifest: Path
) -> None:
    pending_pdf.unlink(missing_ok=True)
    pending_manifest.unlink(missing_ok=True)
    pending_dir.rmdir()


def run(settings: Settings | None = None) -> None:
    settings = settings or Settings()
    logging.basicConfig(level=settings.logging_level)
    notifier = SlackNotifier(
        WebClient(token=settings.slack_bot_token.get_secret_value()),
        settings.slack_channel_id,
    )
    timezone = settings.zoneinfo

    while True:
        now = datetime.now(timezone)
        target = now + timedelta(
            seconds=1
        )  # next_run(now, settings.overview_time, timezone)
        LOGGER.info(f"Next run: {target}")
        time_module.sleep(wait_seconds(now, target))
        try:
            run_once(settings, notifier)
        except Exception as e:
            LOGGER.exception(f"Daily overview failed: {e}")
            ts = notifier.post_message(f"🚨*ERROR*:```{e}```")
            notifier.post_message(f"```{traceback.format_exc()}```", ts=ts)
