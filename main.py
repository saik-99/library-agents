"""
FastAPI server exposing the multi-agent library research pipeline and web interface.

Run:
    uvicorn library_agents.main:app --reload --port 8000
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# Ensure parent directory is in sys.path so `library_agents` package imports resolve correctly
_parent_dir = str(Path(__file__).resolve().parent.parent)
if _parent_dir not in sys.path:
    sys.path.insert(0, _parent_dir)

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from library_agents.graph import library_graph, run_research

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("library_agents")

app = FastAPI(
    title="Library Specialist Agents",
    description=(
        "Multi-agent library research pipeline: Planner, Search Agent (Tavily), "
        "Fundamentals Analyst, Book Categories Finder, Writer, and Reviewer, "
        "coordinated with LangGraph and powered by Groq's free tier."
    ),
    version="1.0.0",
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ResearchRequest(BaseModel):
    request: str = Field(..., description="A book title, author, or reading topic to research.", min_length=3)


class ResearchResponse(BaseModel):
    final_output: str
    plan: dict
    fundamentals: dict
    categories: dict
    sources: list
    review: dict
    revisions: int
    trace: list


@app.get("/")
def root():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {
        "message": "Library Specialist Agents API is running",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "POST /research": "Submit research request (e.g. {'request': 'Sapiens by Yuval Noah Harari'})",
            "GET /research/stream?request=...": "Stream real-time agent execution events"
        },
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/research", response_model=ResearchResponse)
def research(payload: ResearchRequest) -> ResearchResponse:
    try:
        result = run_research(payload.request)
    except RuntimeError as e:
        # Missing API keys, etc. - surface as a clean 400 instead of a 500 stack trace.
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Pipeline failed")
        raise HTTPException(status_code=500, detail="Internal error running the agent pipeline.")

    return ResearchResponse(
        final_output=result.get("final_output", result.get("draft", "")),
        plan=result.get("plan", {}),
        fundamentals=result.get("fundamentals", {}),
        categories=result.get("categories", {}),
        sources=result.get("sources", []),
        review=result.get("review", {}),
        revisions=result.get("revision_count", 0),
        trace=result.get("trace", []),
    )


@app.get("/research/stream")
def research_stream(request: str = Query(..., min_length=3)):
    def event_generator():
        initial_state = {"request": request, "revision_count": 0, "trace": []}
        accumulated_state = dict(initial_state)

        try:
            for event in library_graph.stream(initial_state):
                for node_name, partial_state in event.items():
                    if isinstance(partial_state, dict):
                        accumulated_state.update(partial_state)
                    
                    payload = {
                        "agent": node_name,
                        "partial": partial_state,
                        "accumulated": {
                            "plan": accumulated_state.get("plan", {}),
                            "fundamentals": accumulated_state.get("fundamentals", {}),
                            "categories": accumulated_state.get("categories", {}),
                            "sources": accumulated_state.get("sources", []),
                            "review": accumulated_state.get("review", {}),
                            "revisions": accumulated_state.get("revision_count", 0),
                            "trace": accumulated_state.get("trace", []),
                            "draft": accumulated_state.get("draft", ""),
                            "final_output": accumulated_state.get("final_output", accumulated_state.get("draft", ""))
                        }
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
            
            yield f"data: {json.dumps({'event': 'done', 'final': accumulated_state})}\n\n"
        except Exception as e:
            logger.exception("Streaming pipeline failed")
            yield f"data: {json.dumps({'event': 'error', 'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

