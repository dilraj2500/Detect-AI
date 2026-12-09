"""LangGraph orchestration for agents 1–6.

Every agent node performs work and leaves a trace; uncertain source mappings take
the explicit human-review branch before being persisted.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from ...models import Blocker, Evidence, NormalizedActivity, RawActivity, Task
from ...guardrails import validate_import_record
from ...schemas import Extraction, LinkResult
from ..core import WorkflowState
from ..roles.activity_extraction import extract_activity
from ..roles.blocker_detection import find_blocker
from ..roles.context_linking import link_context
from ..roles.evidence_verification import verify_evidence
from ..roles.reporting import build_ingestion_report
from ..roles.task_status import classify_status


def build_workflow(session):
    def trace(state, agent: str, detail: str, status: str = "completed"):
        return state.get("trace", []) + [{"agent": agent, "status": status, "detail": detail}]

    def ingest(state: WorkflowState):
        pending = []
        for raw_id in state.get("raw_ids", []):
            raw = session.get(RawActivity, raw_id)
            if raw and not session.scalar(select(NormalizedActivity.id).where(NormalizedActivity.raw_id == raw_id)):
                pending.append(raw_id)
        return {"pending_ids": pending, "records": [], "review": state.get("review", []), "trace": trace(state, "Ingest Control", f"Queued {len(pending)} unseen raw activity record(s).")}

    def extraction(state: WorkflowState):
        records, review = [], list(state.get("review", []))
        for raw_id in state.get("pending_ids", []):
            raw = session.get(RawActivity, raw_id)
            if not raw:
                review.append(f"Raw activity {raw_id}: record was unavailable")
                continue
            guardrail=validate_import_record(raw.source_type,{"source_id":raw.source_id,"text":raw.content_reference})
            if not guardrail.allowed:
                review.append(f"Raw activity {raw_id}: rejected by guardrail - {guardrail.reason}")
                continue
            extracted = extract_activity(raw.content_reference)
            if not extracted:
                review.append(f"Raw activity {raw_id}: ignored as irrelevant or insufficient")
                continue
            records.append({"raw_id": raw_id, "extraction": extracted.model_dump()})
        return {"records": records, "review": review, "trace": trace(state, "1. Activity Extraction", f"Extracted {len(records)} structured activity record(s).")}

    def route_review(state: WorkflowState):
        return "human_review" if state.get("review") else "context_linking"

    def human_review(state: WorkflowState):
        return {"trace": trace(state, "Human Review Gate", f"Flagged {len(state.get('review', []))} item(s) for manager review.", "review_required")}

    def context(state: WorkflowState):
        review = list(state.get("review", []))
        for record in state.get("records", []):
            extracted = Extraction.model_validate(record["extraction"])
            linked = link_context(session, extracted)
            record["link"] = linked.model_dump()
            if linked.requires_review:
                review.append(f"Raw activity {record['raw_id']}: uncertain project mapping")
        return {"records": state.get("records", []), "review": review, "trace": trace(state, "2. Context Linking", "Linked each activity to a project or added a review flag.")}

    def status(state: WorkflowState):
        for record in state.get("records", []):
            extracted = Extraction.model_validate(record["extraction"])
            record["status"] = classify_status(session, extracted.title, extracted.action)
        return {"records": state.get("records", []), "trace": trace(state, "3. Task Status", "Applied chronological task-status policy.")}

    def evidence(state: WorkflowState):
        for record in state.get("records", []):
            raw = session.get(RawActivity, record["raw_id"])
            record["verification"] = verify_evidence(raw.source_type, raw.content_reference).model_dump()
        return {"records": state.get("records", []), "trace": trace(state, "4. Evidence Verification", "Classified each source as verified, partial, or unverified.")}

    def blockers(state: WorkflowState):
        for record in state.get("records", []):
            raw = session.get(RawActivity, record["raw_id"])
            blocker = find_blocker(raw.content_reference)
            record["blocker"] = blocker
            if blocker:
                record["status"] = "BLOCKED"
        return {"records": state.get("records", []), "trace": trace(state, "5. Blocker Detection", "Detected explicit dependencies and blockers.")}

    def database(state: WorkflowState):
        review = list(state.get("review", [])); processed = 0
        for record in state.get("records", []):
            raw = session.get(RawActivity, record["raw_id"])
            if not raw or session.scalar(select(NormalizedActivity.id).where(NormalizedActivity.raw_id == raw.id)):
                continue
            extracted = Extraction.model_validate(record["extraction"])
            linked = LinkResult.model_validate(record["link"])
            task = session.scalar(select(Task).where(Task.employee_id == raw.employee_id, Task.project_id == linked.project_id, Task.title == extracted.title))
            if not task:
                task = Task(employee_id=raw.employee_id, project_id=linked.project_id, title=extracted.title, description=extracted.description, status=record["status"])
                session.add(task); session.flush()
            else:
                task.status = record["status"]
            activity = NormalizedActivity(employee_id=raw.employee_id, project_id=linked.project_id, raw_id=raw.id, activity_type=record["status"], description=extracted.description, timestamp=raw.timestamp, confidence=extracted.confidence)
            session.add(activity); session.flush()
            verification = record["verification"]
            session.add(Evidence(task_id=task.id, activity_id=activity.id, evidence_type=raw.source_type, source_url=raw.source_url, verification_status=verification["status"], explanation=verification["explanation"]))
            if record.get("blocker"):
                session.add(Blocker(task_id=task.id, description=record["blocker"], blocker_status="CONFIRMED"))
            if not raw.employee_id:
                review.append(f"Raw activity {raw.id}: missing employee identity")
            processed += 1
        session.commit()
        return {"processed": processed, "review": review, "trace": trace(state, "Database Update", f"Persisted {processed} normalized record(s).")}

    def reporting(state: WorkflowState):
        report = build_ingestion_report(state.get("processed", 0), state.get("review", []))
        return {"report": report, "trace": trace(state, "6. Reporting", report)}

    graph = StateGraph(WorkflowState)
    for name, node in (("ingest", ingest), ("extraction", extraction), ("human_review", human_review), ("context_linking", context), ("task_status", status), ("evidence", evidence), ("blockers", blockers), ("database", database), ("reporting", reporting)):
        graph.add_node(name, node)
    graph.add_edge(START, "ingest"); graph.add_edge("ingest", "extraction")
    graph.add_conditional_edges("extraction", route_review, {"human_review": "human_review", "context_linking": "context_linking"})
    graph.add_edge("human_review", "context_linking"); graph.add_edge("context_linking", "task_status")
    graph.add_edge("task_status", "evidence"); graph.add_edge("evidence", "blockers"); graph.add_edge("blockers", "database")
    graph.add_edge("database", "reporting"); graph.add_edge("reporting", END)
    return graph.compile()
