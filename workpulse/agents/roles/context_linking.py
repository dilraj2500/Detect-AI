"""Agent 2 — links an extracted activity to the most defensible project context."""
from __future__ import annotations
import re
from sqlalchemy import select
from ...models import Project
from ...schemas import Extraction,LinkResult

def link_context(session, extracted: Extraction) -> LinkResult:
    projects=session.scalars(select(Project)).all();haystack=(extracted.project_hint or "")+" "+extracted.description
    exact=[project for project in projects if project.name.lower() in haystack.lower()]
    if len(exact)==1:return LinkResult(project_id=exact[0].id,confidence=.9)
    tokens=set(re.findall(r"\w+",haystack.lower()))
    scored=sorted(((len(tokens & set(re.findall(r"\w+",project.description.lower()+" "+project.name.lower()))),project) for project in projects),reverse=True,key=lambda item:item[0])
    if scored and scored[0][0]>1:return LinkResult(project_id=scored[0][1].id,confidence=.5,requires_review=True)
    return LinkResult(confidence=0,requires_review=True)
