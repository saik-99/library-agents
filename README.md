# Library Specialist Agents

A multi-agent library research pipeline, coordinated with **LangGraph**,
powered by **Groq's free tier** (via the
[awesome-freellm-apis](https://github.com/open-free-llm-api/awesome-freellm-apis)
directory), searching the web through **Tavily**, and served as a local
**FastAPI** endpoint.

Give it a book title, author, or reading topic; it comes back with a
sourced, categorized research report.

## Agents & how they coordinate

```
                 ┌─────────┐
   request ───▶  │ Planner │  → builds objective, sections, search queries
                 └────┬────┘
                      ▼
              ┌───────────────┐
              │ Search Agent  │  → runs Tavily searches, reflects, fills gaps
              └───────┬───────┘
                      ▼
           ┌─────────────────────┐
           │ Fundamentals Analyst│  → extracts title/author/themes/summary
           └──────────┬──────────┘
                      ▼
           ┌─────────────────────┐
           │ Book Categories     │  → genre, subjects, shelf, read-alikes
           │ Finder               │
           └──────────┬──────────┘
                      ▼
                 ┌─────────┐
        ┌───────▶│ Writer  │  → drafts the full Markdown report
        │        └────┬────┘
        │             ▼
        │        ┌──────────┐
        │  no     │ Reviewer │
        └─────────┤ approved?│
          (revise) └────┬─────┘
                    yes  ▼
                        END
```

Each agent is a plain Python function (a LangGraph *node*) that reads the
shared `LibraryState` and returns a partial update - that's the
"coordination": LangGraph merges each agent's output into state and routes
to the next node. The Reviewer↔Writer edge is **conditional**: if the
Reviewer rejects the draft, state routes back to the Writer with feedback;
this is capped by `MAX_REVISIONS` (default 2) so it always terminates.

| Agent | File | Job |
|---|---|---|
| Planner | `agents/planner.py` | Turns the request into an objective, sections, and search queries |
| Search Agent | `agents/search_agent.py` | Runs Tavily searches + a reflection pass for gaps |
| Fundamentals Analyst | `agents/fundamentals_analyst.py` | Extracts core facts from the sources |
| Book Categories Finder | `agents/category_finder.py` | Genre, subjects, shelf placement, read-alikes |
| Writer | `agents/writer.py` | Drafts (and revises) the final Markdown report |
| Reviewer | `agents/reviewer.py` | Quality-gates the draft; approves or sends it back |

## Setup

```bash
cd library_agents
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`:

- **`GROQ_API_KEY`** — free, no credit card: https://console.groq.com/keys
- **`TAVILY_API_KEY`** — free tier (1,000 searches/month): https://app.tavily.com

Groq was picked as the default provider because it's the fastest free
option with no card requirement, per the
[awesome-freellm-apis](https://github.com/open-free-llm-api/awesome-freellm-apis)
directory. Swapping providers is one function: see the commented
`get_llm_openai_compatible` helper in `config.py` — nearly every provider in
that directory (Cerebras, NVIDIA NIM, OpenRouter, Google Gemini, ...) speaks
the same OpenAI-compatible API, so you just change the `base_url`, model
name, and API key env var.

## Run

```bash
uvicorn main:app --reload --port 8000
```

Then:

```bash
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"request": "Give me a research report on Sapiens by Yuval Noah Harari"}'
```

Response shape:

```json
{
  "final_output": "# ... full Markdown report ...",
  "plan": { "objective": "...", "sections": ["..."], "search_queries": ["..."] },
  "fundamentals": { "title": "...", "author": "...", "summary": "..." },
  "categories": { "primary_genre": "...", "comparable_titles": ["..."] },
  "sources": [ { "title": "...", "url": "...", "content": "..." } ],
  "review": { "approved": true, "score": 8, "feedback": "..." },
  "revisions": 1,
  "trace": [ { "agent": "planner", "note": "..." }, ... ]
}
```

Interactive docs are auto-generated at `http://localhost:8000/docs`.

## Tuning

Environment variables (see `.env.example`):

- `GROQ_FAST_MODEL` — used by Planner, Search reflection, Fundamentals, Categories, Reviewer (default `llama-3.1-8b-instant`)
- `GROQ_STRONG_MODEL` — used only by the Writer (default `llama-3.3-70b-versatile`)
- `MAX_REVISIONS` — cap on Reviewer→Writer loops (default `2`)
- `SEARCH_RESULTS_PER_QUERY` — Tavily results per query (default `4`)

## Project layout

```
library_agents/
├── main.py                    # FastAPI app
├── graph.py                   # LangGraph StateGraph (the coordinator)
├── state.py                   # Shared LibraryState schema
├── config.py                  # LLM factory (Groq) + env config
├── utils.py                   # JSON-call helper, source formatting
├── agents/
│   ├── planner.py
│   ├── search_agent.py
│   ├── fundamentals_analyst.py
│   ├── category_finder.py
│   ├── writer.py
│   └── reviewer.py
├── tools/
│   └── tavily_tool.py
├── requirements.txt
└── .env.example
```
