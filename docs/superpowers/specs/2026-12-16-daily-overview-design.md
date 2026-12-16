# TDEmocracy Slack Daily Overview

## Goal

Run a small Python service that posts a daily Slack overview of new
TDEmocracy reports:

- count distinct `report.object.id` values;
- attach a multi-page PDF with one photometry lightcurve plot per received
  report.

The daily window is based on the bot's receive time and a configured IANA
timezone.

## Design

The process runs a single scheduling loop. At the configured local posting
time it calls:

```python
listen_to_nuclear_stream(
    start_at=StartPosition.LATEST,
    until_eos=True,
    settings=tdemocracy_settings,
)
```

The `tdemocracy` package opens the configured Kafka topic with an explicitly
configured persistent consumer `group_id`, so Kafka offsets provide the
reports since the previous call. A new group starts at the latest stream
position. The service does not maintain a daemon consumer or a report list.

While consuming the finite batch:

1. Add each `report.object.id` to a set.
2. Render that report's `report.photometry` points immediately into a
   `matplotlib.backends.backend_pdf.PdfPages` document.
3. Keep no report objects after the page is rendered.

After the stream reaches its current end, upload the PDF with the Slack Web
API and post the distinct-object count to the configured channel. If the
batch is empty, send a text-only overview and do not upload an empty PDF.
After a successful overview, the loop waits until the next configured local
posting time.

## Configuration

Use one `pydantic-settings` settings model with `.env` support. Slack-specific
settings include:

- `SLACK_BOT_TOKEN` (required)
- `SLACK_CHANNEL_ID` (required Slack channel ID, not a channel name)
- `OVERVIEW_TIME` (required, `HH:MM`)
- `TIMEZONE` (required IANA timezone)

TDEmocracy settings are loaded by the same `pydantic-settings` model:

- `TDEMOCRACY_USERNAME` (required)
- `TDEMOCRACY_PASSWORD` (required)
- `TDEMOCRACY_GROUP_ID` (required and persistent)
- `TDEMOCRACY_TOPIC` (optional, using the package default)

The package requires Python 3.11 or newer.

## Components

- `Settings`: validates Slack, TDEmocracy, and daily schedule configuration.
- `create_lightcurve_pdf(reports, path)`: consumes reports, writes pages, and
  returns the distinct-object count. The iterator is consumed once.
- `SlackNotifier`: uploads the PDF and sends the summary using `slack_sdk`.
- `main`: waits for the configured local time, consumes one finite stream batch,
  and sends the overview.

Keep the components as functions/classes only where they own a distinct
responsibility; do not add a persistence layer, scheduler dependency, or
background worker.

## Error handling

- Invalid or missing environment configuration fails during startup.
- Stream, plotting, and Slack errors are logged and leave the process running.
- A completed report batch is retained in a small local pending-delivery
  directory until Slack upload and summary delivery both succeed.
- Kafka consumer offsets are relied on for progress; the pending directory is
  only a delivery retry spool, not a report database.

## Testing

Add focused tests for:

- settings parsing and timezone-aware schedule calculation;
- distinct object counting while rendering one page per report;
- empty batches;
- Slack calls receiving the expected summary and PDF path.

Use fake reports and a fake Slack client; do not connect to Kafka or Slack in
tests.

## Non-goals

- Historical backfill or a database.
- Continuous message-level notifications.
- Multiple channels or multiple daily reports.
- Historical report storage or a database.
