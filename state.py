"""
Shared state that flows through the LangGraph graph.

Every agent node receives the current LibraryState and returns a partial
dict of updates. LangGraph merges those updates into the running state,
which is how the agents "hand off" work to one another.
"""
from __future__ import annotations

from typing import Any, List, Optional, TypedDict


class SearchHit(TypedDict, total=False):
    title: str
    url: str
    content: str
    score: float


class SearchBatch(TypedDict, total=False):
    query: str
    results: List[SearchHit]


class ReviewResult(TypedDict, total=False):
    approved: bool
    score: int  # 1-10
    feedback: str
    issues: List[str]


class LibraryState(TypedDict, total=False):
    # --- input ---
    request: str  # the user's original request (book title, topic, author, etc.)

    # --- planner output ---
    plan: dict  # {objective, audience, depth, sections, search_queries}

    # --- search agent output ---
    search_batches: List[SearchBatch]
    sources: List[SearchHit]  # flattened, deduped list used for citations

    # --- fundamentals analyst output ---
    fundamentals: dict

    # --- book categories finder output ---
    categories: dict

    # --- writer output ---
    draft: str

    # --- reviewer output ---
    review: ReviewResult
    revision_count: int

    # --- final ---
    final_output: str

    # --- trace, for debugging / transparency in the API response ---
    trace: List[dict]


def log_step(state: LibraryState, agent: str, note: str) -> dict:
    """Helper: append one trace entry without mutating the caller's list."""
    trace = list(state.get("trace", []))
    trace.append({"agent": agent, "note": note})
    return {"trace": trace}
