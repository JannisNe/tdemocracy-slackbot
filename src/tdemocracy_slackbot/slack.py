from pathlib import Path

from slack_sdk import WebClient


class SlackNotifier:
    def __init__(self, client: WebClient, channel: str):
        self.client = client
        self.channel = channel

    def post_message(self, text: str, ts: str | None = None) -> str:
        response = self.client.chat_postMessage(
            channel=self.channel, text=text, thread_ts=ts
        )
        return response["message"]["ts"]

    def send_summary(self, text: str, pdf_path: Path | None) -> str:
        ts = self.post_message(text=text)
        if pdf_path is not None:
            self.client.files_upload_v2(
                channel=self.channel, file=pdf_path, thread_ts=ts
            )
        return ts
