"""Safe source ingestion: canonicalize, deduplicate, then run the local workflow."""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable

from sqlalchemy import select

from .agents.workflow import build_workflow
from .guardrails import validate_import_record
from .models import ConnectedSource, Employee, RawActivity


def _timestamp(value) -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, str):
        try:
            return parsedate_to_datetime(value).replace(tzinfo=None)
        except (TypeError, ValueError):
            pass
    return datetime.utcnow()


def _employee_for_identity(session, identity: str | None):
    if not identity:
        return None
    lowered = identity.lower()
    employees = session.scalars(select(Employee)).all()
    return next((employee for employee in employees if employee.email.lower() in lowered or employee.name.lower() in lowered), None)


def _source_status(session, source_type: str, status: str):
    source = session.scalar(select(ConnectedSource).where(ConnectedSource.employee_id.is_(None), ConnectedSource.source_type == source_type))
    if not source:
        source = ConnectedSource(employee_id=None, source_type=source_type, connection_status=status)
        session.add(source)
    else:
        source.connection_status = status
    source.last_sync_at = datetime.utcnow()


def ingest_records(session, source_type: str, records: Iterable[dict]) -> dict:
    """Store unseen source records only, then normalize through LangGraph."""
    inserted_ids: list[int] = []
    skipped = rejected = 0
    for record in records:
        check=validate_import_record(source_type,record)
        if not check.allowed:
            rejected += 1
            continue
        source_id = str(record["source_id"])
        already_seen = session.scalar(select(RawActivity.id).where(RawActivity.source_type == source_type, RawActivity.source_id == source_id))
        if already_seen:
            skipped += 1
            continue
        identity = record.get("sender") or record.get("author")
        employee = _employee_for_identity(session, identity)
        content=check.value
        raw = RawActivity(employee_id=employee.id if employee else None, source_type=source_type, source_id=source_id, source_url=record.get("url", ""), content_reference=content, timestamp=_timestamp(record.get("timestamp")))
        session.add(raw)
        session.flush()
        inserted_ids.append(raw.id)
    session.commit()
    if inserted_ids:
        build_workflow(session).invoke({"raw_ids": inserted_ids, "review": []})
    _source_status(session, source_type, "CONNECTED")
    session.commit()
    return {"inserted": len(inserted_ids), "skipped": skipped, "rejected": rejected}
