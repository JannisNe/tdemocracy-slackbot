import json
import logging
import time as time_module
import traceback
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from astropy.time import Time
from hop.io import StartPosition
from slack_sdk import WebClient
from tdemocracy.listen import listen_to_nuclear_stream
from tdemocracy.model import NuclearTransientReport
from tqdm import tqdm

from tdemocracy_slackbot.config import Settings, next_run, wait_seconds
from tdemocracy_slackbot.report import render_reports
from tdemocracy_slackbot.slack import SlackNotifier

LOGGER = logging.getLogger(__name__)


def get_detection_time_range(report: NuclearTransientReport):
    phot = report.photometry
    detection_times = [p.time for p in phot if p.flux / p.fluxerr >= 5]
    return min(detection_times), max(detection_times)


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
            tqdm(
                listen_to_nuclear_stream(
                    start_at=StartPosition.EARLIEST,
                    until_eos=True,
                    settings=settings.tdemocracy_settings,
                ),
                desc="Collecting reports",
            )
        )
        LOGGER.info(f"Got {len(reports)} reports")

        # select new reports and render them
        object_ids = {r.object.id for r in reports}
        new_reports = []
        current_mjd = Time.now().mjd
        for oid in object_ids:
            o_reports = [r for r in reports if r.object.id == oid]
            times = np.array([get_detection_time_range(r) for r in o_reports]).T
            if (current_mjd - min(times[0])) < settings.max_age:
                oldest = np.argmax(times[1])
                new_reports.append(o_reports[oldest])
        n_new = len(new_reports)
        if n_new:
            render_reports(new_reports, pdf_path, settings.max_n)

        now = datetime.now(settings.zoneinfo)
        heading = f"*Daily digest on {now.strftime('%Y-%m-%d %H:%M')}*"

        count = len(object_ids)
        summary = (
            f"{heading}\n"
            f" {count} unique objects since last time.\n"
            f" {n_new} objects younger than {settings.max_age} days"
        )
        if n_new:
            pending_dir.mkdir(parents=True, exist_ok=True)
            pending_pdf.write_bytes(pdf_path.read_bytes())
            pending_manifest.write_text(json.dumps({"count": count}))
            notifier.send_summary(summary, pending_pdf)
            _clear_pending(pending_dir, pending_pdf, pending_manifest)
        else:
            notifier.send_summary(summary, None)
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
        target = next_run(now, settings.overview_time, timezone)
        LOGGER.info(f"Next run: {target}")
        time_module.sleep(wait_seconds(now, target))
        try:
            run_once(settings, notifier)
        except Exception as e:
            LOGGER.exception(f"Daily overview failed: {e}")
            ts = notifier.post_message(f"🚨*ERROR*:```{e}```")
            notifier.post_message(f"```{traceback.format_exc()}```", ts=ts)
