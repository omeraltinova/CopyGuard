from __future__ import annotations

import json
from collections.abc import AsyncIterator

from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from backend.config import DEFAULT_SETTINGS, AppConfig, get_config
from backend.db.models import Base, Setting
from backend.json_util import json_loads_dict_default

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine(config: AppConfig | None = None) -> AsyncEngine:
    global _engine
    if config is not None:
        return _create_engine(config.database_url)
    if _engine is None:
        _engine = _create_engine(get_config().database_url)
    return _engine


def get_session_factory(config: AppConfig | None = None) -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if config is not None:
        return async_sessionmaker(get_engine(config), expire_on_commit=False)
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session


def _create_engine(database_url: str) -> AsyncEngine:
    kwargs = {"echo": False}
    if database_url.startswith("sqlite+aiosqlite"):
        kwargs["connect_args"] = {"timeout": 30.0}
    engine = create_async_engine(database_url, **kwargs)
    if database_url.startswith("sqlite+aiosqlite"):
        _configure_sqlite(engine)
    return engine


def _configure_sqlite(engine: AsyncEngine) -> None:
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


async def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


async def init_database(config: AppConfig | None = None) -> None:
    app_config = config or get_config()
    app_config.ensure_config_file()

    if config is not None:
        engine = create_async_engine(app_config.database_url, echo=False)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
    else:
        engine = get_engine()
        session_factory = get_session_factory()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await migrate_schema(connection)

    async with session_factory() as session:
        await seed_default_settings(session)

    if config is not None:
        await engine.dispose()


async def seed_default_settings(session: AsyncSession) -> None:
    for key, value in DEFAULT_SETTINGS.items():
        existing = await session.scalar(select(Setting).where(Setting.key == key))
        if existing is None:
            session.add(Setting(key=key, value=json.dumps(value, ensure_ascii=False)))
        else:
            existing.value = json.dumps(
                _normalize_setting_value(
                    key,
                    json_loads_dict_default(existing.value, DEFAULT_SETTINGS[key]),
                ),
                ensure_ascii=False,
            )
    await session.commit()


async def migrate_schema(connection) -> None:
    pair_cols = {
        row[1]
        for row in (await connection.execute(text("PRAGMA table_info(similarity_pairs)"))).all()
    }
    sub_cols = {
        row[1]
        for row in (await connection.execute(text("PRAGMA table_info(submissions)"))).all()
    }
    run_cols = {
        row[1]
        for row in (await connection.execute(text("PRAGMA table_info(analysis_runs)"))).all()
    }

    if "run_id" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN run_id VARCHAR(36)"))
    await connection.execute(
        text("CREATE INDEX IF NOT EXISTS ix_similarity_pairs_run_id ON similarity_pairs(run_id)")
    )

    if "sections_json" not in sub_cols:
        await connection.execute(text("ALTER TABLE submissions ADD COLUMN sections_json TEXT"))
    if "topic_cluster" not in sub_cols:
        await connection.execute(text("ALTER TABLE submissions ADD COLUMN topic_cluster INTEGER"))
    if "topic_keywords" not in sub_cols:
        await connection.execute(text("ALTER TABLE submissions ADD COLUMN topic_keywords TEXT"))
    if "included_in_analysis" not in sub_cols:
        await connection.execute(
            text("ALTER TABLE submissions ADD COLUMN included_in_analysis BOOLEAN DEFAULT 1")
        )
    if "max_section_semantic" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN max_section_semantic REAL"))
    if "max_section_ngram" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN max_section_ngram REAL"))
    if "max_section_label" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN max_section_label VARCHAR(64)"))
    if "section_breakdown" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN section_breakdown TEXT"))
    if "tfidf_score" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN tfidf_score REAL"))
    if "chunk_overlap_score" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN chunk_overlap_score REAL"))
    if "document_semantic_score" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN document_semantic_score REAL"))
    if "hybrid_score" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN hybrid_score REAL"))
    if "risk_band" not in pair_cols:
        await connection.execute(text("ALTER TABLE similarity_pairs ADD COLUMN risk_band VARCHAR(16)"))
    if "skip_llm" not in run_cols:
        await connection.execute(text("ALTER TABLE analysis_runs ADD COLUMN skip_llm BOOLEAN DEFAULT 0"))


def _normalize_setting_value(key: str, current: dict) -> dict:
    value = {**DEFAULT_SETTINGS[key], **current}

    if key == "llm":
        model = value.get("model")
        if isinstance(model, str) and model.startswith("openrouter/"):
            value["model"] = model.removeprefix("openrouter/")
        provider = value.get("provider")
        value["provider"] = provider if isinstance(provider, str) and provider else "openrouter"
        value["api_base"] = value.get("api_base") or DEFAULT_SETTINGS["llm"]["api_base"]
        value["api_key"] = None

    if key == "embedding":
        value = {
            "mode": "local",
            "local_model": value.get("local_model") or DEFAULT_SETTINGS["embedding"]["local_model"],
        }

    return value
