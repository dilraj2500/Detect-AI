"""Agent 3 — preserves cautious task state using chronological local context."""
from __future__ import annotations
from sqlalchemy import select
from ...models import NormalizedActivity

def classify_status(session,title: str,proposed: str) -> str:
    rows=session.scalars(select(NormalizedActivity).where(NormalizedActivity.description.ilike(f"%{title[:25]}%")).order_by(NormalizedActivity.timestamp)).all()
    return "BLOCKED" if "BLOCKED" in [row.activity_type for row in rows][-2:] else proposed
