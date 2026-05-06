# CopyGuard

**Turkish documentation:** [README.md](README.md)

CopyGuard is a local-first plagiarism and similarity analysis application for Turkish student assignments. It organizes files by course and assignment, stores each analysis run separately, lets reviewers inspect suspicious pairs, and exports HTML/CSV/SVG/PNG/table reports.

## Highlights

- Text extraction from `.docx`, `.pdf`, `.pptx`, `.md`, and `.txt`
- Turkish text cleaning, normalization, shingling, and section detection
- Hybrid analysis with MinHash, TF-IDF, embeddings, section scores, block overlap, and optional LLM comments
- Full AI mode that evaluates pairs directly with the selected LLM provider
- Separate persisted analysis runs with run history and comparison
- Side-by-side comparison of Hybrid and Full AI results
- SSE-based live analysis updates in the UI
- Search, filtering, sorting, and paginated HTML reports for large results
- CSV, HTML, SVG, PNG, and table outputs

## Requirements

| Requirement | Note |
|---|---|
| Python | `3.11+` |
| Backend package manager | `uv` recommended |
| Frontend | Node.js and npm |
| LLM features | OpenRouter/OpenAI-compatible or Anthropic-compatible API key |
| Embeddings | The Hugging Face model may be downloaded on first use |

## Quick Start

```bash
make install
cp .env.example .env
make start-all
```

The app is served at:

```text
http://127.0.0.1:8000
```

Development mode runs the frontend and backend as separate processes:

```bash
make dev
```

Development URLs:

| Service | URL |
|---|---|
| Frontend | `http://localhost:3000` |
| Backend API | `http://127.0.0.1:8000` |

## Configuration

Copy `.env.example` to `.env` and fill the values you need. `.env` is ignored by git; never commit real API keys.

Key variables:

| Variable | Purpose |
|---|---|
| `KOPYA_TESPIT_LLM_API_KEY` | Provider API key for Full AI mode or LLM comments |
| `KOPYA_TESPIT_OPENROUTER_API_KEY` | Legacy OpenRouter variable; still supported as a fallback |
| `KOPYA_TESPIT_LLM_MODEL` | LLM model id |
| `KOPYA_TESPIT_LLM_API_BASE` | OpenRouter/OpenAI/Anthropic-compatible base URL or full endpoint |
| `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` | Local sentence-transformers model |
| `KOPYA_TESPIT_APP_DIR` | Database, upload, and model-cache directory |

Default data directory:

```text
~/.kopya-tespit/
```

This directory stores the SQLite database, uploaded files, persisted settings, and local model cache.

## User Flow

1. Create or select a course from the left sidebar.
2. Create an assignment under that course.
3. Upload `.docx`, `.pdf`, `.pptx`, `.md`, or `.txt` files.
4. Select an analysis mode from the `Hazırlık` tab.
5. Start analysis and follow progress in the UI.
6. Inspect suspicious pairs side by side in the `İnceleme` tab.
7. Mark pairs as `İşaretli` or `İncelendi`.
8. Export HTML, CSV, table, SVG, or PNG reports from the `Raporlar` tab.

Analysis modes:

| Mode | Description |
|---|---|
| Hybrid fast | Runs local signals; LLM calls are off by default |
| Full AI | Evaluates pairs directly with the LLM |
| Compare both | Produces Hybrid and Full AI runs and shows differences |

## Public Materials

Demo files, benchmark data, and presentations are centralized here:

```text
materials/
```

| Folder | Contents |
|---|---|
| `materials/sample-assignments/` | Sample `.docx` and `.txt` assignments for manual testing and demos |
| `materials/benchmarks/` | Benchmark datasets, result reports, and raw outputs |
| `materials/presentations/` | Presentation HTML/PDF files and speaker notes |

See [materials/README.md](materials/README.md) for the detailed index.

## Reports

Reports are generated for the selected analysis run. Separate runs are not overwritten; changing the selected run updates report and visualization links accordingly.

| Output | Contents |
|---|---|
| HTML report | Pair search, risk/status filters, sorting, and pagination |
| Pair scores CSV | All pair scores |
| High-risk CSV | High-risk pairs only |
| Document summary CSV | Topics, keywords, and nearest neighbors |
| Visual reports | Semantic heatmap, topic distribution, cluster plot, dendrogram |
| Table views | Paginated HTML tables for large datasets instead of SVG/PNG |

For large datasets, visualizations are capped automatically. Use HTML tables and CSV reports for full data.

## Commands

| Command | Description |
|---|---|
| `make install` | Install backend and frontend dependencies |
| `make dev` | Start frontend `:3000` and backend `:8000` development servers |
| `make build` | Static-export Next.js and copy output to `backend/static/` |
| `make start` | Start the backend server; requires a prior build |
| `make start-all` | Build frontend and start backend |
| `python -m pytest` | Run tests |
| `ruff check backend tests` | Run backend lint checks |
| `npm --prefix frontend run lint` | Run frontend lint checks |
| `python -m backend.eval.benchmark` | Run the MinHash benchmark evaluation |

## API Summary

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET/POST` | `/api/courses` | List and create courses |
| `GET/PATCH/DELETE` | `/api/courses/{id}` | Course detail, update, and delete |
| `POST` | `/api/courses/{id}/assignments` | Create assignment |
| `GET/PATCH/DELETE` | `/api/assignments/{id}` | Assignment detail, update, and delete |
| `POST` | `/api/assignments/{id}/submissions` | Upload files |
| `POST` | `/api/assignments/{id}/analyze` | Start analysis |
| `POST` | `/api/assignments/{id}/pause` | Pause analysis |
| `POST` | `/api/assignments/{id}/resume` | Resume analysis |
| `POST` | `/api/assignments/{id}/stop` | Stop analysis |
| `POST` | `/api/assignments/{id}/reset-analysis` | Reset analysis results |
| `GET` | `/api/assignments/{id}/events` | Live analysis events |
| `GET` | `/api/assignments/{id}/runs` | Analysis run history |
| `GET` | `/api/assignments/{id}/runs/compare` | Hybrid and Full AI comparison |
| `GET` | `/api/assignments/{id}/pairs?run_id=...` | Pairs for the selected run |
| `GET` | `/api/assignments/{id}/report.html?run_id=...` | HTML report |
| `GET` | `/api/assignments/{id}/report.csv?run_id=...` | CSV report |
| `GET` | `/api/assignments/{id}/visuals/{name}.svg?run_id=...` | SVG visualization |
| `GET` | `/api/assignments/{id}/visuals/{name}.png?run_id=...` | PNG visualization |
| `GET` | `/api/pairs/{id}` | Pair detail and full text |
| `PATCH` | `/api/pairs/{id}` | Update pair status |
| `GET/PUT` | `/api/settings` | Read and update settings |

## Documentation

| File | Contents |
|---|---|
| [docs/README.md](docs/README.md) | Documentation index |
| [docs/architecture.md](docs/architecture.md) | Runtime layout, repository map, and analysis flow |
| [docs/configuration.md](docs/configuration.md) | Environment variables and settings precedence |
| [backend/eval/README.md](backend/eval/README.md) | Benchmark CLI notes |
| [PLAN.md](PLAN.md) | Architecture plan and design decisions |

## Limitations

- Scanned PDFs/OCR are out of scope.
- Full AI mode and LLM comments require a valid provider API key.
- The local embedding model may take time to download on first use.
- SVG/PNG visuals are summarized for very large assignment sets; full data remains available in tables and CSV reports.
