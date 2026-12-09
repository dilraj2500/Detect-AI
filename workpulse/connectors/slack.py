"""Read-only Slack connector for explicitly authorized channels."""
from __future__ import annotations

from datetime import datetime, timezone


def slack_records(token: str, channel_ids: list[str], oldest: float | None = None) -> list[dict]:
    """Fetch messages from manager-authorized channel IDs without modifying Slack."""
    from slack_sdk import WebClient

    client = WebClient(token=token)
    records: list[dict] = []
    for channel_id in channel_ids:
        response = client.conversations_history(channel=channel_id, oldest=oldest or 0, limit=200)
        for message in response.get("messages", []):
            timestamp = datetime.fromtimestamp(float(message["ts"]), tz=timezone.utc).replace(tzinfo=None)
            records.append({
                "source_id": f"{channel_id}:{message['ts']}",
                "url": f"https://app.slack.com/client/{channel_id}/{message['ts'].replace('.', '')}",
                "text": message.get("text", ""),
                "author": message.get("user", ""),
                "timestamp": timestamp,
                "channel_id": channel_id,
                "thread_ts": message.get("thread_ts", ""),
            })
    return records
