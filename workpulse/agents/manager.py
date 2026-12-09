"""Manager-facing agent: plans, uses local evidence tools, drafts gated follow-ups, and audits every run."""
from __future__ import annotations

import re
from datetime import datetime
from typing import TypedDict

from sqlalchemy import select

from ..models import ActionDraft, AgentRun, Employee, Evidence, Task
from ..guardrails import validate_question


STOP_WORDS = {
    "the", "and", "for", "with", "this", "that", "what", "which", "did", "does", "have", "has",
    "rahul", "please", "check", "show", "tell", "about", "work", "task", "tasks", "employee",
}


class ManagerAgentState(TypedDict, total=False):
    objective: str
    employee_id: int | None
    draft_follow_up: bool
    plan: list[dict]
    trace: list[dict]
    task_ids: list[int]
    evidence: list[dict]
    decision: str
    summary: str
    action_draft: str | None
    action_employee_id: int | None
    run_id: int
    draft_id: int | None


def _language(question: str) -> str:
    q = question.casefold()
    if re.search(r"[\u0900-\u097f]", question):
        return "hindi"
    if any(piece in q for piece in (" kya", " kaam", " is hafte", " ne ", " hai", " kyu", " kitna")):
        return "hinglish"
    return "english"


def _intent(question: str) -> str:
    q = question.casefold()
    if any(word in q for word in ("blocked", "atka", "रुका", "अटका")):
        return "BLOCKED"
    if any(word in q for word in ("pending", "baaki", "बाकी", "लंबित")):
        return "PENDING"
    if any(word in q for word in ("complete", "completed", "poora", "pura", "पूरा", "किया", "done", "finished")):
        return "COMPLETED"
    return "ANY"


def _terms(question: str) -> set[str]:
    return {term for term in re.findall(r"[a-z0-9]+", question.casefold()) if len(term) > 2 and term not in STOP_WORDS}


def _matched_employee_id(session, question: str, selected_id: int | None) -> int | None:
    if selected_id:
        return selected_id
    q = question.casefold()
    for employee in session.scalars(select(Employee)).all():
        full = employee.name.casefold()
        first = full.split()[0]
        if full in q or first in q:
            return employee.id
    return None


def _plan(objective: str, employee_id: int | None, draft_follow_up: bool) -> list[dict]:
    intent = _intent(objective)
    steps = [
        {"agent": "Planner", "tool": "intent classifier", "detail": f"Find {intent.lower()} work evidence."},
        {"agent": "Evidence Retriever", "tool": "SQLite task search", "detail": "Search authorized local task records."},
        {"agent": "Evidence Verifier", "tool": "evidence ledger", "detail": "Check source-level verification status."},
        {"agent": "Decision Agent", "tool": "policy engine", "detail": "Return confirmed, partial, not confirmed, or unavailable."},
    ]
    if draft_follow_up:
        steps.append({"agent": "Action Agent", "tool": "draft generator", "detail": "Draft a follow-up only if proof is weak; wait for manager approval."})
    if employee_id:
        steps[1]["detail"] += " Scope is limited to the selected employee."
    return steps


def _find_tasks(session, objective: str, employee_id: int | None) -> list[Task]:
    intent = _intent(objective)
    source_filter = "github" if "github" in objective.casefold() else ""
    q = select(Task).order_by(Task.updated_at.desc())
    if employee_id:
        q = q.where(Task.employee_id == employee_id)
    candidates = list(session.scalars(q).all())
    if source_filter:
        source_task_ids = set(session.scalars(select(Evidence.task_id).where(Evidence.evidence_type == source_filter)).all())
        candidates = [task for task in candidates if task.id in source_task_ids]
    if intent != "ANY":
        matching_status = [task for task in candidates if task.status == intent]
        if matching_status:
            candidates = matching_status
    terms = _terms(objective)
    if not terms:
        return candidates[:8]

    def score(task: Task) -> int:
        haystack = " ".join((task.title, task.description, task.status, task.project.name if task.project else "")).casefold()
        return sum(term in haystack for term in terms)

    ranked = sorted(candidates, key=lambda task: (score(task), task.updated_at), reverse=True)
    return [task for task in ranked if score(task) > 0][:8] or candidates[:6]


def _evidence(session, tasks: list[Task]) -> list[dict]:
    rows: list[dict] = []
    for task in tasks:
        records = list(session.scalars(select(Evidence).where(Evidence.task_id == task.id)).all())
        if not records:
            rows.append({"task_id": task.id, "task": task.title, "project": task.project.name if task.project else "Unmapped", "status": task.status, "source": "No evidence", "verification": "MISSING"})
        for item in records:
            rows.append({"task_id": task.id, "task": task.title, "project": task.project.name if task.project else "Unmapped", "status": task.status, "source": item.source_url or "No source URL", "verification": item.verification_status, "explanation": item.explanation})
    return rows


def _decision(tasks: list[Task], evidence: list[dict]) -> str:
    if not tasks:
        return "UNAVAILABLE"
    if any(task.status == "BLOCKED" for task in tasks):
        return "NOT_CONFIRMED"
    has_verified = any(row["verification"] == "VERIFIED" for row in evidence)
    if all(task.status == "COMPLETED" for task in tasks) and has_verified:
        return "CONFIRMED"
    if any(task.status == "COMPLETED" for task in tasks):
        return "PARTIALLY_CONFIRMED"
    return "NOT_CONFIRMED"


def _summary(tasks: list[Task], decision: str, language: str) -> str:
    count = len(tasks)
    if language == "hindi":
        lead = {"CONFIRMED": "रिकॉर्ड और स्वतंत्र प्रमाण से पुष्टि हुई।", "PARTIALLY_CONFIRMED": "काम पूरा दिख रहा है, लेकिन स्वतंत्र प्रमाण अधूरा है।", "NOT_CONFIRMED": "रिकॉर्ड से काम पूरा होने की पुष्टि नहीं होती।", "UNAVAILABLE": "इस अनुरोध के लिए कोई मिलान रिकॉर्ड नहीं मिला।"}[decision]
        return f"{lead} {count} संबंधित कार्य और उनके source-level प्रमाण नीचे दिखाए गए हैं।"
    if language == "hinglish":
        lead = {"CONFIRMED": "Records aur independent proof se confirmation mili hai.", "PARTIALLY_CONFIRMED": "Work complete dikh raha hai, lekin independent proof incomplete hai.", "NOT_CONFIRMED": "Records se work completion confirm nahi hota.", "UNAVAILABLE": "Is request ke liye matching record nahi mila."}[decision]
        return f"{lead} Neeche {count} relevant task aur source-level proof diya hai."
    lead = {"CONFIRMED": "Confirmed by the work record and independent evidence.", "PARTIALLY_CONFIRMED": "The work is marked complete, but independent proof is incomplete.", "NOT_CONFIRMED": "The available records do not confirm completion.", "UNAVAILABLE": "No matching work record is available for this request."}[decision]
    return f"{lead} {count} relevant task(s) and their source-level evidence are shown below."


def _draft(employee: Employee | None, objective: str, decision: str, language: str) -> str:
    name = employee.name if employee else "there"
    if language == "hindi":
        return f"नमस्ते {name},\n\nमैंने यह कार्य जाँचा: {objective}\nवर्तमान निर्णय: {decision}. कृपया काम की वर्तमान स्थिति और कोई source link (PR, commit, report या दस्तावेज़) साझा करें ताकि रिकॉर्ड अपडेट हो सके।\n\nधन्यवाद"
    if language == "hinglish":
        return f"Hi {name},\n\nMaine yeh work check kiya: {objective}\nCurrent decision: {decision}. Please current status aur proof link (PR, commit, report ya document) share kar do, taaki record update ho sake.\n\nThanks"
    return f"Hi {name},\n\nI checked this work item: {objective}\nCurrent decision: {decision}. Please share the current status and a supporting source link (PR, commit, report, or document) so the record can be updated.\n\nThanks"


def build_manager_agent(session):
    """Compatibility entry point; LangGraph topology is centralized in graphs/manager.py."""
    from .graphs.manager import build_manager_graph
    return build_manager_graph(session)


def run_manager_agent(session, objective: str, employee_id: int | None = None, draft_follow_up: bool = False) -> dict:
    guardrail=validate_question(objective)
    if not guardrail.allowed:
        trace=[{"step":"Guardrail validation","status":"blocked","detail":guardrail.reason}]
        result={"summary":f"Guardrail validation blocked this request: {guardrail.reason}","task_ids":[],"evidence":[]}
        run=AgentRun(objective=objective.strip()[:1200],status="REJECTED",decision="REJECTED_BY_GUARDRAIL",plan_json="[]",tool_trace_json=__import__("json").dumps(trace),result_json=__import__("json").dumps(result))
        session.add(run);session.commit()
        return {"run_id":run.id,"draft_id":None,"decision":"REJECTED_BY_GUARDRAIL","summary":result["summary"],"evidence":[],"plan":[],"trace":trace}
    return build_manager_agent(session).invoke({"objective": guardrail.value, "employee_id": employee_id, "draft_follow_up": draft_follow_up})


def approve_action_draft(session, draft_id: int) -> ActionDraft | None:
    draft = session.get(ActionDraft, draft_id)
    if not draft or draft.status != "PENDING_APPROVAL":
        return draft
    draft.status = "APPROVED_NOT_SENT"
    draft.approved_at = datetime.utcnow()
    session.commit()
    return draft
