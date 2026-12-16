# TDEmocracy Slack Daily Overview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a daily Python service that consumes new TDEmocracy reports, counts distinct objects, renders their photometry as a multi-page PDF, and sends the result to Slack.

**Architecture:** A single scheduling loop calls `listen_to_nuclear_stream(until_eos=True)` at the configured local time. Reports are rendered directly into `PdfPages`; only a set of object IDs is retained for the count. Slack delivery uses `slack_sdk.WebClient`, and Kafka consumer-group offsets provide progress between calls.

**Tech Stack:** Python 3.11+, `tdemocracy`, `pydantic-settings`, `slack-sdk`, `matplotlib`, `zoneinfo`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-daily-overview-design.md`

## Global Constraints

- The service uses `tdemocracy.listen.listen_to_nuclear_stream(until_eos=True)`.
- The daily window is based on bot receive time and a configured IANA timezone.
- Configuration comes from environment variables or `.env` through `pydantic-settings`.
- Do not add a persistence layer, scheduler dependency, or background worker.
- Keep no report objects after their PDF page is rendered.
- The package requires Python 3.11 or newer.

## Review Focus

- A missing or malformed `OVERVIEW_TIME` or `TIMEZONE` must fail during settings validation; test in Task 1.
- A posting time must be interpreted in the configured timezone, including the next-day boundary; test in Task 1.
- Reports with repeated object IDs must produce one unique-object count but one page per report; test in Task 2.
- Reports with no photometry must not crash the PDF generation path; test in Task 2.
- Slack upload failure must be surfaced to the orchestration loop without being silently treated as success; test in Task 3.

---

### Task 1: Configuration and daily scheduling

**Files:**
- Modify: `pyproject.toml`
- Modify: `src/tdemocracy_slackbot/__init__.py`
- Create: `src/tdemocracy_slackbot/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces `Settings` in `config.py` with required fields `slack_bot_token: SecretStr`, `slack_channel: str`, `overview_time: datetime.time`, and `timezone: str`.
- Produces `next_run(now: datetime, overview_time: time, timezone: ZoneInfo) -> datetime`.
- Produces `wait_seconds(now: datetime, target: datetime) -> float`.
- The console script `tdemocracy-slackbot` continues to call `tdemocracy_slackbot.main`.

- [ ] **Step 1: Add failing settings and schedule tests**

  Add tests that:
  - load `SLACK_BOT_TOKEN=x`, `SLACK_CHANNEL=#alerts`, `OVERVIEW_TIME=09:30`, and `TIMEZONE=Europe/Amsterdam`;
  - assert the parsed time and timezone values;
  - reject a missing token and an invalid time;
  - assert `next_run` returns today at 09:30 before that time and tomorrow at 09:30 after it;
  - assert `wait_seconds` returns zero for a past target and the exact positive duration for a future target.

- [ ] **Step 2: Run the focused tests and verify failure**

  Run: `pytest tests/test_config.py -q`

  Expected: FAIL because `config.py` and its interfaces do not yet exist.

- [ ] **Step 3: Add runtime dependencies and implement `Settings`**

  Update `pyproject.toml` to require Python `>=3.11` and add `tdemocracy`, `pydantic-settings`, `slack-sdk`, and `matplotlib`. Implement `Settings(BaseSettings)` with `SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")`; parse `OVERVIEW_TIME` as `datetime.time`, validate `TIMEZONE` with `ZoneInfo`, and keep the Slack token secret.

- [ ] **Step 4: Implement `next_run` and `wait_seconds`**

  Use `zoneinfo.ZoneInfo` and timezone-aware datetimes. `next_run` should combine the local date and configured time, returning the next occurrence when `now` is at or after today’s posting time.

- [ ] **Step 5: Keep the package entry point importable**

  Replace the placeholder `main()` body with an import of the orchestration entry point that will be added in Task 3, without starting external services during module import.

- [ ] **Step 6: Run the focused tests and verify they pass**

  Run: `pytest tests/test_config.py -q`

  Expected: PASS.

- [ ] **Step 7: Commit**

  ```bash
  git add pyproject.toml src/tdemocracy_slackbot/__init__.py src/tdemocracy_slackbot/config.py tests/test_config.py
  git commit -m "feat: add daily overview configuration"
  ```

### Task 2: Stream reports into a lightcurve PDF

**Files:**
- Create: `src/tdemocracy_slackbot/report.py`
- Test: `tests/test_report.py`

**Interfaces:**
- Consumes an iterable of report-like objects exposing `object.id` and `photometry`; photometry points expose `time`, `flux`, `fluxerr`, and `band`.
- Produces `render_reports(reports: Iterable[object], output_path: Path) -> int`, returning the number of distinct object IDs and writing one PDF page per report.

- [ ] **Step 1: Add failing PDF tests**

  Add tests with lightweight fake report/photometry objects that:
  - pass two reports with the same object ID and assert the return value is `1`;
  - open the generated PDF with `pypdf`-free test logic by mocking `PdfPages.savefig` and assert it is called once per report;
  - pass an empty photometry sequence and assert one page is still generated;
  - pass an empty report iterator and assert the return value is `0` and no page is generated.

- [ ] **Step 2: Run the focused tests and verify failure**

  Run: `pytest tests/test_report.py -q`

  Expected: FAIL because `report.py` does not yet exist.

- [ ] **Step 3: Implement `render_reports`**

  Open `PdfPages(output_path)` once, add each `report.object.id` to a set, group the report’s photometry by `band`, plot `time` against `flux` with `fluxerr` as error bars, label axes and bands, save one figure per report, close each figure, and return `len(object_ids)`. Do not retain reports after each iteration.

- [ ] **Step 4: Run the focused tests and verify they pass**

  Run: `pytest tests/test_report.py -q`

  Expected: PASS.

- [ ] **Step 5: Commit**

  ```bash
  git add src/tdemocracy_slackbot/report.py tests/test_report.py
  git commit -m "feat: render tdemocracy lightcurves"
  ```

### Task 3: Slack delivery and single-process orchestration

**Files:**
- Create: `src/tdemocracy_slackbot/slack.py`
- Create: `src/tdemocracy_slackbot/app.py`
- Test: `tests/test_app.py`

**Interfaces:**
- `SlackNotifier(client: WebClient, channel: str)` exposes `send_summary(text: str, pdf_path: Path | None) -> None`.
- `run_once(settings: Settings, notifier: SlackNotifier) -> int` calls `listen_to_nuclear_stream(until_eos=True)`, renders the finite batch, sends the summary, and returns the distinct-object count.
- `run(settings: Settings | None = None) -> None` schedules `run_once` once per local day using Task 1’s scheduling helpers.

- [ ] **Step 1: Add failing notifier and orchestration tests**

  Add tests that:
  - assert `send_summary` calls `files_upload_v2` with the configured channel and PDF path, then `chat_postMessage` with the distinct-object summary;
  - assert an empty batch sends `0` and does not upload a PDF;
  - monkeypatch `listen_to_nuclear_stream` with two fake reports and assert `run_once` returns the distinct count and sends the generated PDF;
  - make the fake Slack client raise an exception and assert `run_once` propagates it rather than reporting success.

- [ ] **Step 2: Run the focused tests and verify failure**

  Run: `pytest tests/test_app.py -q`

  Expected: FAIL because `slack.py` and `app.py` do not yet exist.

- [ ] **Step 3: Implement `SlackNotifier`**

  Use `slack_sdk.WebClient`. Upload a non-empty PDF with `files_upload_v2(channel=..., file=...)`, then post the summary with `chat_postMessage(channel=..., text=...)`. Let Slack API errors propagate to the caller.

- [ ] **Step 4: Implement `run_once`**

  Create a `TemporaryDirectory`, pass its PDF path to `render_reports(listen_to_nuclear_stream(until_eos=True), path)`, send `Daily overview: {count} unique objects.` and the PDF when count is nonzero, and send text only when count is zero. Keep the report iterator streaming; do not build a report list.

- [ ] **Step 5: Implement `run` and wire `main`**

  Load `Settings`, construct `WebClient(token=settings.slack_bot_token.get_secret_value())` and `SlackNotifier`, calculate the next local run time, sleep until it, run one batch, log failures with `logger.exception`, and continue scheduling the next day. Wire `tdemocracy_slackbot.main` to call `app.run`.

- [ ] **Step 6: Run the full test suite**

  Run: `pytest -q`

  Expected: PASS with no network calls.

- [ ] **Step 7: Run the package entry point smoke check**

  Run: `python -c "from tdemocracy_slackbot import main; print(main.__name__)"`

  Expected: PASS without opening Kafka or Slack.

- [ ] **Step 8: Commit**

  ```bash
  git add src/tdemocracy_slackbot/slack.py src/tdemocracy_slackbot/app.py src/tdemocracy_slackbot/__init__.py tests/test_app.py
  git commit -m "feat: send daily tdemocracy overview to Slack"
  ```
