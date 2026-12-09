"""Agent 6 — emits a grounded, compact ingestion report for the audit trail."""
from __future__ import annotations

def build_ingestion_report(processed: int,review: list[str]) -> str:
    return f"Processed {processed} activities; {len(review)} require human review."
