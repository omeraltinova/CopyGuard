# Configuration

## Environment variables

Project prefix: `KOPYA_TESPIT_`. Settings are loaded via `pydantic-settings` from `.env` in the project root (see `backend/config.py`).

Copy `.env.example` to `.env` and set at minimum:

| Variable | Purpose |
|----------|---------|
| `KOPYA_TESPIT_LLM_API_KEY` | Provider API key for LLM judge and full-AI mode |
| `KOPYA_TESPIT_OPENROUTER_API_KEY` | Legacy OpenRouter API key variable; still supported as a fallback |

Optional overrides (lock UI/database values when set):

| Variable | Effect |
|----------|--------|
| `KOPYA_TESPIT_LLM_MODEL` | Forces LLM model id |
| `KOPYA_TESPIT_LLM_API_BASE` | OpenRouter/OpenAI-compatible base URL, Anthropic base URL, or full chat/messages URL |
| `KOPYA_TESPIT_LLM_MAX_TOKENS`, `KOPYA_TESPIT_LLM_TEMPERATURE` | Generation limits |
| `KOPYA_TESPIT_LLM_FULL_AI_MAX_CHARS_PER_SUBMISSION` | Truncation per file in full-AI mode |
| `KOPYA_TESPIT_LLM_MAX_RETRIES`, `KOPYA_TESPIT_LLM_RETRY_*`, `KOPYA_TESPIT_LLM_REQUEST_DELAY_SECONDS` | Retry/backoff on 429 |
| `KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL` | HuggingFace id for sentence-transformers |
| `KOPYA_TESPIT_APP_DIR` | Overrides the app data directory (`app.db`, uploads, settings, model cache) |

Logging: `KOPYA_TESPIT_LOG_LEVEL` (default `INFO`).

Full commented template: [.env.example](../.env.example).

## Public repository note

Do not commit `.env`, API keys, downloaded models, uploaded assignments, or local SQLite files. The repository ignores those paths by default; keep real runtime data under `~/.kopya-tespit/` or another private `KOPYA_TESPIT_APP_DIR`.

## Application directory (`~/.kopya-tespit`)

Created at startup when missing:

```
~/.kopya-tespit/
├── app.db              # SQLite database
├── config.json         # Persisted UI/API settings (API key not stored here by default flow)
├── uploads/            # Uploaded assignment files
└── models/             # Hugging Face / embedding cache target
```

Paths are defined on `AppConfig` in `backend/config.py`.

## Settings precedence

1. **Defaults** in code (`DEFAULT_SETTINGS` in `backend/config.py`): LLM, embedding, thresholds, scoring weights, clustering.
2. **`config.json`** merged into defaults (missing keys filled).
3. **Environment variables** override specific keys for LLM/embedding when set (and may strip those keys from API updates so the deployment stays locked).

Effective settings used by the pipeline merge defaults + stored JSON + env; see `resolve_settings_effective()` and `apply_env_to_merged()` in `backend/config.py`.

## Related documentation

- Quick start and environment summary: [README.md](../README.md).
- Full JSON schema and pipeline triggers: [PLAN.md](../PLAN.md) §6–7.
