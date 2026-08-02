"""
Reviewer agent.

Checks the Writer's draft against the fundamentals/categories it should be
grounded in, and either approves it or sends it back with concrete feedback.
Capped by MAX_REVISIONS so the graph can never loop forever.
"""
from __future__ import annotations

from library_agents.config import MAX_REVISIONS, get_llm
from library_agents.state import LibraryState, log_step
from library_agents.utils import call_json

SYSTEM_PROMPT = """You are the Reviewer on a library research team, quality-gating
a draft before it ships. Compare the draft against the fundamentals and
categories it should be grounded in.

Reply with ONLY JSON:
{
  "approved": true/false,
  "score": 1-10,
  "feedback": "one paragraph of actionable feedback",
  "issues": ["specific", "bullet", "issues", "if", "any"]
}

Approve (true) unless there's a real problem: unsupported/invented facts,
missing required sections, or a section that contradicts the fundamentals.
Don't nitpick style if the substance is sound.
"""


def reviewer_node(state: LibraryState) -> dict:
    llm = get_llm(role="fast", temperature=0.0)
    user_prompt = (
        f"Required sections: {state.get('plan', {}).get('sections', [])}\n\n"
        f"Fundamentals:\n{state.get('fundamentals', {})}\n\n"
        f"Categories:\n{state.get('categories', {})}\n\n"
        f"Draft:\n{state.get('draft', '')}"
    )
    review = call_json(llm, SYSTEM_PROMPT, user_prompt)

    revision_count = state.get("revision_count", 0)
    updates: dict = {}

    if not review.get("approved", True) and revision_count >= MAX_REVISIONS:
        # Out of revisions - ship what we have rather than loop forever.
        review["approved"] = True
        review["feedback"] = (review.get("feedback", "") + " (max revisions reached, shipping as-is)").strip()
    elif not review.get("approved", True):
        updates["revision_count"] = revision_count + 1

    updates["review"] = review
    if review.get("approved"):
        updates["final_output"] = state.get("draft", "")

    note = "Approved draft" if review.get("approved") else f"Requested revision (score {review.get('score')})"
    updates.update(log_step(state, "reviewer", note))
    return updates
