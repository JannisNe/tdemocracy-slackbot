from pathlib import Path

from slack_sdk import WebClient


class SlackNotifier:
    def __init__(self, client: WebClient, channel: str):
        self.client = client
        self.channel = channel

    def send_summary(self, text: str, pdf_path: Path | None) -> None:
        if pdf_path is not None:
            self.client.files_upload_v2(channel=self.channel, file=pdf_path)
        self.client.chat_postMessage(channel=self.channel, text=text)
