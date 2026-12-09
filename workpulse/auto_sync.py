"""Safe, read-only polling for sources that a manager has already connected."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from .connectors.github import github_records
from .connectors.gmail import fetch_messages, gmail_service
from .connectors.slack import slack_records
from .db import SessionLocal
from .models import ConnectedSource
from .sync import ingest_records


def _connected_sources(session):
    return {
        source.source_type: source
        for source in session.scalars(select(ConnectedSource)).all()
        if source.connection_status == "CONNECTED"
    }


def auto_sync_is_due(session, interval_minutes:int, now:datetime|None=None) -> bool:
    """Rate-limit polling globally, even if multiple browser sessions are open."""
    now=now or datetime.utcnow()
    sources=list(_connected_sources(session).values())
    if not sources:
        return False
    latest=max((source.last_sync_at for source in sources if source.last_sync_at),default=None)
    return latest is None or now-latest>=timedelta(minutes=interval_minutes)


def _window_start(source, now:datetime, fallback_days:int) -> datetime:
    if source and source.last_sync_at:
        # Re-read a small overlap. ingest_records removes duplicates by source ID.
        return source.last_sync_at-timedelta(days=1)
    return now-timedelta(days=fallback_days)


def auto_sync_configured_sources(session_factory=SessionLocal, now:datetime|None=None) -> dict:
    """Sync only previously connected sources configured in local environment variables.

    This performs no external write, no OAuth prompt, and no source deletion. Each source is
    deduplicated by its native source ID before the local agent workflow receives it.
    """
    now=now or datetime.utcnow()
    lookback_days=max(1,int(os.getenv("WORKPULSE_AUTO_SYNC_LOOKBACK_DAYS","14")))
    results={}
    with session_factory() as session:
        sources=_connected_sources(session)

        if "gmail" in sources:
            try:
                secret_file=os.getenv("GOOGLE_CLIENT_SECRETS","")
                token_file=Path("tokens/gmail_token.json")
                if not secret_file or not Path(secret_file).exists() or not token_file.exists():
                    raise RuntimeError("Gmail auto-sync is waiting for an existing local OAuth connection.")
                sender=os.getenv("WORKPULSE_GMAIL_SENDER","").strip()
                subject=os.getenv("WORKPULSE_GMAIL_SUBJECT","").strip()
                if not sender and not subject:
                    raise RuntimeError("Add WORKPULSE_GMAIL_SENDER or WORKPULSE_GMAIL_SUBJECT to limit Gmail auto-sync to authorized work mail.")
                service=gmail_service(secret_file,str(token_file),interactive=False)
                start=_window_start(sources["gmail"],now,lookback_days).date().isoformat()
                end=(now+timedelta(days=1)).date().isoformat()
                results["gmail"]=ingest_records(session,"gmail",fetch_messages(service,start,end,sender=sender,subject=subject))
            except Exception as error:
                results["gmail"]={"error":str(error)}

        if "github" in sources:
            try:
                repositories=[name.strip() for name in os.getenv("GITHUB_REPOSITORIES","").split(",") if name.strip()]
                if not repositories:
                    raise RuntimeError("Add GITHUB_REPOSITORIES to .env to enable GitHub auto-sync.")
                start=_window_start(sources["github"],now,lookback_days)-timedelta(minutes=5)
                records=[]
                for repository in repositories:
                    records.extend(github_records(os.getenv("GITHUB_TOKEN") or None,repository,since=start))
                results["github"]=ingest_records(session,"github",records)
            except Exception as error:
                results["github"]={"error":str(error)}

        if "slack" in sources:
            try:
                token=os.getenv("SLACK_BOT_TOKEN","")
                channels=[channel.strip() for channel in os.getenv("SLACK_CHANNEL_IDS","").split(",") if channel.strip()]
                if not token or not channels:
                    raise RuntimeError("Slack auto-sync needs SLACK_BOT_TOKEN and SLACK_CHANNEL_IDS in .env.")
                start=_window_start(sources["slack"],now,lookback_days).replace(tzinfo=timezone.utc).timestamp()
                results["slack"]=ingest_records(session,"slack",slack_records(token,channels,oldest=start))
            except Exception as error:
                results["slack"]={"error":str(error)}

    return results
