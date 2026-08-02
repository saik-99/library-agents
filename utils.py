"""
Small shared helpers used by multiple agents.
"""
from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text.strip()).strip()


def call_json(llm: BaseChatModel, system_prompt: str, user_prompt: str) -> dict[str, Any]:
    """Call an LLM and parse its reply as JSON, with one retry if parsing fails."""
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    response = llm.invoke(messages)
    raw = _strip_fences(response.content if isinstance(response.content, str) else str(response.content))

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # One repair attempt: ask the model to fix its own output.
        repair_messages = messages + [
            HumanMessage(
                content=(
                    "Your previous reply was not valid JSON. Reply again with ONLY "
                    "valid JSON, no prose, no markdown fences.\n\nPrevious reply:\n" + raw
                )
            )
        ]
        response2 = llm.invoke(repair_messages)
        raw2 = _strip_fences(
            response2.content if isinstance(response2.content, str) else str(response2.content)
        )
        return json.loads(raw2)  # let this raise if it's still broken


_MAX_CHARS_PER_SOURCE = 400  # keeps total prompt within Groq free-tier TPM limit


def format_sources(sources: list[dict], max_sources: int = 4) -> str:
    """Render deduped source list as a numbered block the LLM can cite by number.

    Each source's content is truncated to ``_MAX_CHARS_PER_SOURCE`` characters
    so the combined prompt stays within the Groq free-tier token-per-minute limit.
    """
    lines = []
    for i, s in enumerate(sources[:max_sources], start=1):
        content = s.get('content', '')
        if len(content) > _MAX_CHARS_PER_SOURCE:
            content = content[:_MAX_CHARS_PER_SOURCE] + "…"
        lines.append(f"[{i}] {s.get('title', 'untitled')} — {s.get('url', '')}\n{content}")
    return "\n\n".join(lines) if lines else "(no sources found)"
