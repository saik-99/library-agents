"""
Central configuration: env vars, model selection, LLM factory.

Uses Groq's free OpenAI-compatible API (via langchain-groq) as the default
model provider, per https://github.com/open-free-llm-api/awesome-freellm-apis.
"""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_groq import ChatGroq

ENV_PATH = Path(__file__).resolve().parent / ".env"

def _reload_env():
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    load_dotenv(override=True)

_reload_env()

FAST_MODEL = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
STRONG_MODEL = os.getenv("GROQ_STRONG_MODEL", "llama-3.3-70b-versatile")

def get_groq_api_key() -> str | None:
    _reload_env()
    return os.getenv("GROQ_API_KEY")

def get_tavily_api_key() -> str | None:
    _reload_env()
    return os.getenv("TAVILY_API_KEY")

MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "2"))
SEARCH_RESULTS_PER_QUERY = int(os.getenv("SEARCH_RESULTS_PER_QUERY", "4"))


def _require_key(name: str, value: str | None) -> None:
    if not value or not value.strip() or value.strip() == '""':
        raise RuntimeError(
            f"{name} is not set. Copy .env.example to .env and fill it in, "
            f"or export {name} before starting the server."
        )


def get_llm(role: str = "fast", temperature: float = 0.3) -> ChatGroq:
    """Return a Groq chat model.

    role="fast"   -> small/cheap model, used for planning + reviewing
    role="strong" -> larger model, used for writing the final deliverable
    """
    key = get_groq_api_key()
    _require_key("GROQ_API_KEY", key)
    
    fast_model = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
    strong_model = os.getenv("GROQ_STRONG_MODEL", "llama-3.3-70b-versatile")
    model = strong_model if role == "strong" else fast_model

    # Remove enclosing quotes if present in env string
    clean_key = key.strip().strip('"').strip("'")
    return ChatGroq(model=model, temperature=temperature, api_key=clean_key)

