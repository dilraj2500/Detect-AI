"""Backward-compatible import path for the ingestion LangGraph.

Actual orchestration lives in :mod:`workpulse.agents.graphs.ingestion`.
"""
from .graphs.ingestion import build_workflow

__all__ = ["build_workflow"]
