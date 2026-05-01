# AGENTS.md

## Project overview

CopyGuard (Turkish plagiarism/intihal detection). Python 3.11 FastAPI backend + Next.js 16 frontend, served on a single port in production.

## Commands

```
make install         # uv sync + npm install
make dev             # dev: frontend :3000 + backend :8000 (separate processes)
make build           # next build + copy static → backend/static/
make start           # backend only (requires prior build)
make start-all       # build + start (single port :8000)
```

Backend package is `backend`, not `kopya-tespit` (pyproject.toml `[tool.setuptools.packages.find] include = ["backend*"]`).

```bash
python -m pytest                                  # all tests (asyncio_mode=auto)
python -m backend.main                            # run backend directly
python -m backend.core.cli <assignment_id>        # CLI analysis
python -m backend.eval.benchmark                  # MinHash benchmark eval
ruff format backend tests                          # format
ruff check backend tests                           # lint (line-length=100, py311)
npm --prefix frontend run lint                     # frontend lint
```

## Build pipeline

Frontend is static-exported. `npm --prefix frontend run build` runs `next build && node scripts/copy-static.mjs` which copies `frontend/out/` → `backend/static/`. FastAPI serves these files in production. **If you change frontend code, you must rebuild** for the backend to see changes (not needed in `make dev` mode, where Next.js dev server proxies `/api` to the backend).

## Database & migrations

Despite `alembic.ini` existing, migrations are **handled inline** by `migrate_schema()` in `backend/db/session.py` — it uses `PRAGMA table_info` checks and `ALTER TABLE ADD COLUMN` on startup. **Do not run alembic commands**; they will break.

Database lives at `~/.kopya-tespit/app.db` (SQLite via aiosqlite). The directory also contains `uploads/`, `config.json`, and downloaded embedding models.

## Code conventions (from PLAN.md §13)

1. **SQLAlchemy 2.x style only**: `Mapped[...]` + `mapped_column()`. No legacy `Column()`.
2. **Async-first**: all I/O must be async. Sync is allowed only for CPU-bound work.
3. **Language split**: UI text, error messages, log messages in **Turkish**. Code, docstrings, commit messages in **English**.
4. **No new dependencies without justification**. Document the reason if a new library is added.
5. **Every core/ai module requires at least 1 unit test**.

## Settings system

Settings are stored as JSON in `config.json` in the app directory. Environment variables (prefix `KOPYA_TESPIT_`) override locked settings. The config is managed by `backend/config.py` (pydantic-settings). Key env vars:

- `KOPYA_TESPIT_OPENROUTER_API_KEY` — required for LLM features
- `KOPYA_TESPIT_LLM_MODEL` — defaults to `anthropic/claude-3.5-haiku`
- `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` — defaults to `intfloat/multilingual-e5-large`

Copy `.env.example` to `.env` before first run.

## Architecture notes

- `backend/core/` — No I/O, pure computation (MinHash, shingling, normalization, extraction, scoring, topics, sections, matcher)
- `backend/ai/` — Embedding model loading, OpenRouter LLM client, semantic matching
- `backend/pipeline/orchestrator.py` — Main analysis pipeline (SSE events, run coordination). The largest file (~1500 lines).
- `backend/api/` — FastAPI routers. SSE endpoint at `/api/assignments/{id}/analyze/stream`.
- `backend/db/models.py` — All SQLAlchemy models (Course, Assignment, Submission, AnalysisRun, SimilarityPair, Setting)
- `frontend/app/page.tsx` — Entire frontend in a single page (App Router, SPA-style). Rebuilds to static files.

## Testing

Tests live in `tests/`, mirroring the source structure. `tests/conftest.py` only adds the project root to `sys.path` — no fixtures, no test DB setup. Tests hit the FastAPI app directly via `httpx.AsyncClient` (no running server needed). `pytest-asyncio` with `asyncio_mode = "auto"` handles async test functions without decorators.

## No CI / no hooks

There are no GitHub Actions, no pre-commit hooks, no CI pipelines. Linting and testing are run manually.

## Additional docs

- `PLAN.md` — Turkish-language architecture plan and agent conventions (§13). Authoritative for design decisions.
- `docs/architecture.md` — Runtime diagram, repository map, analysis flow
- `docs/configuration.md` — Environment variables, settings precedence
- `backend/eval/README.md` — Benchmark CLI usage
