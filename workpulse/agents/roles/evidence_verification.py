"""Agent 4 — distinguishes a work claim from independently verifiable proof."""
from __future__ import annotations
from ...schemas import Verification

def verify_evidence(source_type: str,text: str) -> Verification:
    low=text.lower()
    if source_type=="github" and ("merged" in low or "commit" in low):return Verification(status="VERIFIED",explanation="GitHub commit or merged pull request provides repository evidence.")
    if source_type=="document":return Verification(status="PARTIALLY_VERIFIED",explanation="Document supports the reported work but is not independent completion proof.")
    return Verification(status="UNVERIFIED",explanation="This communication records a claim; it does not independently prove completion.")
