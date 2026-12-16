# TDEmocracy Slackbot

Posts a daily overview of new TDEmocracy reports to Slack:

- distinct `report.object.id` count;
- one photometry lightcurve page per report in a PDF.

## Setup

Create `.env`:

```dotenv
SLACK_BOT_TOKEN=xoxb-...
SLACK_CHANNEL_ID=C0123456789
OVERVIEW_TIME=09:30
TIMEZONE=Europe/Amsterdam

TDEMOCRACY_USERNAME=...
TDEMOCRACY_PASSWORD=...
TDEMOCRACY_GROUP_ID=tdemocracy-slackbot
```

`TDEMOCRACY_TOPIC` is optional and uses the `tdemocracy` default.
`TDEMOCRACY_GROUP_ID` must stay stable so Kafka resumes from the previous
position. A new group starts at the latest stream position.

The Slack app needs the bot scopes `chat:write` and `files:write`. Invite the
bot to the target channel. Use the channel ID, not its `#name`.

Run:

```bash
uv sync
uv run tdemocracy-slackbot
```