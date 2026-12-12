"""LangGraph orchestration for agent 7, the Manager Agent."""
from __future__ import annotations

import json

from langgraph.graph import END, START, StateGraph

from ...models import ActionDraft, AgentRun, Employee, Task
from ...language import response_language
from ..manager import ManagerAgentState, _decision, _draft, _evidence, _find_tasks, _matched_employee_id, _plan, _summary


def build_manager_graph(session):
    def plan(state: ManagerAgentState):
        employee_id = _matched_employee_id(session, state["objective"], state.get("employee_id"))
        return {"employee_id": employee_id, "plan": _plan(state["objective"], employee_id, state.get("draft_follow_up", False)), "trace": [{"step": "Plan", "status": "completed", "detail": "Selected local tools and safety policy."}]}

    def retrieve(state: ManagerAgentState):
        tasks = _find_tasks(session, state["objective"], state.get("employee_id"))
        return {"task_ids": [task.id for task in tasks], "trace": state["trace"] + [{"step": "Retrieve", "status": "completed", "detail": f"Searched SQLite and selected {len(tasks)} task record(s)."}]}

    def verify(state: ManagerAgentState):
        tasks = [task for task_id in state.get("task_ids", []) if (task := session.get(Task, task_id))]
        evidence = _evidence(session, tasks)
        return {"evidence": evidence, "trace": state["trace"] + [{"step": "Verify", "status": "completed", "detail": f"Checked {len(evidence)} source-level evidence record(s)."}]}

    def decide(state: ManagerAgentState):
        tasks = [task for task_id in state.get("task_ids", []) if (task := session.get(Task, task_id))]
        decision = _decision(tasks, state.get("evidence", []))
        return {"decision": decision, "summary": _summary(tasks, decision, response_language(state["objective"])), "trace": state["trace"] + [{"step": "Decide", "status": "completed", "detail": f"Policy decision: {decision}."}]}

    def action(state: ManagerAgentState):
        should_draft = state.get("draft_follow_up", False) and state.get("decision") != "CONFIRMED"
        employee = session.get(Employee, state["employee_id"]) if state.get("employee_id") else None
        content = _draft(employee, state["objective"], state["decision"], response_language(state["objective"])) if should_draft else None
        detail = "Created approval-gated follow-up draft." if content else "No follow-up draft needed."
        return {"action_draft": content, "action_employee_id": employee.id if employee else None, "trace": state["trace"] + [{"step": "Act", "status": "awaiting approval" if content else "skipped", "detail": detail}]}

    def audit(state: ManagerAgentState):
        result = {"summary": state["summary"], "task_ids": state.get("task_ids", []), "evidence": state.get("evidence", [])}
        run = AgentRun(objective=state["objective"], decision=state["decision"], plan_json=json.dumps(state["plan"]), tool_trace_json=json.dumps(state["trace"]), result_json=json.dumps(result))
        session.add(run); session.flush(); draft_id = None
        if state.get("action_draft"):
            draft = ActionDraft(agent_run_id=run.id, employee_id=state.get("action_employee_id"), content=state["action_draft"])
            session.add(draft); session.flush(); draft_id = draft.id
        session.commit()
        return {"run_id": run.id, "draft_id": draft_id, "trace": state["trace"] + [{"step": "Audit", "status": "completed", "detail": f"Saved agent run #{run.id}."}]}

    graph = StateGraph(ManagerAgentState)
    for name, node in (("plan", plan), ("retrieve", retrieve), ("verify", verify), ("decide", decide), ("action", action), ("audit", audit)):
        graph.add_node(name, node)
    graph.add_edge(START, "plan"); graph.add_edge("plan", "retrieve"); graph.add_edge("retrieve", "verify")
    graph.add_edge("verify", "decide"); graph.add_edge("decide", "action"); graph.add_edge("action", "audit"); graph.add_edge("audit", END)
    return graph.compile()
