# Architecture overview

**CopyGuard** is a local-first Turkish plagiarism detector for university assignments. One FastAPI process serves the API and the static Next.js export from `backend/static/` on a single port (default `8000`).

## Runtime layout

```mermaid
flowchart LR
  subgraph client [Browser]
    UI[Next.js SPA]
  end
  subgraph server [Python process]
    API[FastAPI routers]
    Pipe[pipeline/orchestrator]
    Core[core: extract, normalize, MinHash]
    AI[ai: embeddings, LLM client]
    DB[(SQLite)]
  end
  subgraph disk [User home]
    AppDir["~/.kopya-tespit"]
  end
  UI --> API
  API --> Pipe
  Pipe --> Core
  Pipe --> AI
  API --> DB
  API --> AppDir
```

## Repository map

| Area | Role |
|------|------|
| `backend/main.py` | FastAPI app, static mounts (`/_next`, `/assets`), SPA fallback to `index.html` |
| `backend/api/` | REST: courses, assignments (upload, analyze, SSE), submissions, pairs, settings |
| `backend/core/` | Document extraction, Turkish normalization, shingling, MinHash, section detection, CLI |
| `backend/ai/` | Local sentence-transformers embeddings, semantic matching, provider-compatible LLM client/judge |
| `backend/pipeline/` | Orchestrates hybrid vs full-AI analysis and scoring |
| `backend/db/` | SQLAlchemy models, async session, startup migrations |
| `frontend/` | Next.js App Router UI; `npm run build` copies output into `backend/static/` |
| `tests/` | pytest: core, API, AI, eval |
| `materials/` | Public demo assets: sample assignments, benchmark datasets/results, presentations |

## Analysis flow (hybrid, simplified)

1. **Upload:** Files are stored under `uploads/{assignment_id}/`; text is extracted and section labels detected (`sections_json`).
2. **Candidates:** MinHash, embeddings, section n-grams, and TF-IDF each propose suspicious pairs; unions form `pair_keys`.
3. **Scoring:** Per-pair signals are combined into hybrid risk bands (LOW/MED/HIGH); optional LLM classification runs only when enabled and triggers fire.
4. **Persistence:** `analysis_runs` and `similarity_pairs` store scores, spans, and optional LLM output.

For thresholds, trigger logic, and ER diagram detail, see [PLAN.md](../PLAN.md) §5–6.

## Development vs production-style run

| Mode | Command | URLs |
|------|---------|------|
| Production-style | `make start-all` | Single origin: app at `http://127.0.0.1:8000` |
| Development | `make dev` | Frontend `http://localhost:3000`, API `http://127.0.0.1:8000` (`/api/*` is proxied by the Next.js route handler) |
