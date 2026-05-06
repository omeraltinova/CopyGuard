from __future__ import annotations

import argparse
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.assignments import router as assignments_router
from backend.api.courses import router as courses_router
from backend.api.pairs import router as pairs_router
from backend.api.settings import router as settings_router
from backend.api.submissions import router as submissions_router
from backend.db.session import dispose_engine, init_database
from backend.pipeline.orchestrator import (
    pause_running_analyses_for_shutdown,
    recover_stale_runs,
    shutdown_analysis_tasks,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_FILE = STATIC_DIR / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await init_database()
    await recover_stale_runs()
    try:
        yield
    finally:
        await shutdown_analysis_tasks()
        try:
            await pause_running_analyses_for_shutdown()
        finally:
            await dispose_engine()


app = FastAPI(title="CopyGuard", version="0.1.0", lifespan=lifespan)
app.include_router(courses_router)
app.include_router(assignments_router)
app.include_router(submissions_router)
app.include_router(pairs_router)
app.include_router(settings_router)


@app.get("/api/health")
async def health() -> dict[str, bool]:
    return {"ok": True}


NEXT_STATIC_DIR = STATIC_DIR / "_next"
ASSETS_DIR = STATIC_DIR / "assets"

if NEXT_STATIC_DIR.exists():
    app.mount("/_next", StaticFiles(directory=NEXT_STATIC_DIR), name="next-static")

if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


@app.get("/{path:path}", response_model=None)
async def serve_frontend(path: str) -> FileResponse | dict[str, str]:
    if path:
        try:
            requested_file = (STATIC_DIR / path).resolve(strict=False)
            requested_file.relative_to(STATIC_DIR.resolve())
        except ValueError:
            requested_file = None
        if requested_file is not None and requested_file.is_file():
            return FileResponse(requested_file)
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)
    return {
        "message": "Frontend build bulunamadı. Lütfen frontend klasöründe npm run build çalıştırın."
    }


def _configure_logging() -> None:
    raw = os.environ.get("KOPYA_TESPIT_LOG_LEVEL", "INFO")
    level = getattr(logging, str(raw).upper(), None)
    if not isinstance(level, int):
        level = logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    dtf = "%Y-%m-%d %H:%M:%S"
    if not logging.root.handlers:
        logging.basicConfig(level=level, format=fmt, datefmt=dtf)
    else:
        logging.getLogger().setLevel(level)
    logging.getLogger("backend").setLevel(level)
    for noisy in (
        "httpx",
        "httpcore",
        "sentence_transformers",
        "torch",
        "transformers",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> None:
    _configure_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.dev,
    )


if __name__ == "__main__":
    main()
