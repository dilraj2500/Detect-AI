"""Compatibility facade for the individually implemented ingestion agents.

New code should import a specific agent module. This facade keeps older callers and
tests stable while composing the same seven-agent architecture.
"""
from __future__ import annotations

from typing import Optional, TypedDict

from sqlalchemy import select

from ..models import Blocker, Evidence, NormalizedActivity, RawActivity, Task
from .roles.activity_extraction import STATUS_WORDS, extract_activity
from .roles.blocker_detection import find_blocker
from .roles.context_linking import link_context
from .roles.evidence_verification import verify_evidence
from .roles.task_status import classify_status


class WorkflowState(TypedDict, total=False):
    raw_ids: list[int]
    pending_ids: list[int]
    records: list[dict]
    processed: int
    review: list[str]
    trace: list[dict]
    report: str


def process_raw_activity(session, raw: RawActivity) -> tuple[Optional[Task], list[str]]:
    """Legacy one-record helper composed from the dedicated agent functions."""
    extracted = extract_activity(raw.content_reference)
    if not extracted:
        return None, ["Extraction ignored irrelevant or insufficient content."]
    link = link_context(session, extracted)
    task = session.scalar(select(Task).where(Task.employee_id == raw.employee_id, Task.project_id == link.project_id, Task.title == extracted.title))
    if not task:
        task = Task(employee_id=raw.employee_id, project_id=link.project_id, title=extracted.title, description=extracted.description, status=extracted.action)
        session.add(task); session.flush()
    else:
        task.status = classify_status(session, task.title, extracted.action)
    activity = NormalizedActivity(employee_id=raw.employee_id, project_id=link.project_id, raw_id=raw.id, activity_type=task.status, description=extracted.description, timestamp=raw.timestamp, confidence=extracted.confidence)
    session.add(activity); session.flush()
    verification = verify_evidence(raw.source_type, raw.content_reference)
    session.add(Evidence(task_id=task.id, activity_id=activity.id, evidence_type=raw.source_type, source_url=raw.source_url, verification_status=verification.status, explanation=verification.explanation))
    blocker = find_blocker(raw.content_reference)
    if blocker:
        task.status = "BLOCKED"; session.add(Blocker(task_id=task.id, description=blocker, blocker_status="CONFIRMED"))
    review = []
    if link.requires_review: review.append(f"Raw activity {raw.id}: uncertain project mapping")
    if not raw.employee_id: review.append(f"Raw activity {raw.id}: missing employee identity")
    return task, review
