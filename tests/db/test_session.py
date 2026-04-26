import json
from pathlib import Path

from sqlalchemy import inspect, select

from backend.config import DEFAULT_SETTINGS, AppConfig
from backend.db.models import Setting
from backend.db.session import get_engine, get_session_factory, init_database


async def test_init_database_creates_sqlite_and_default_settings(tmp_path: Path) -> None:
    config = AppConfig(app_dir=tmp_path / "app-data")

    await init_database(config)

    assert config.database_path.exists()
    assert config.config_path.exists()

    engine = get_engine(config)
    async with engine.connect() as connection:
        tables = await connection.run_sync(lambda sync_connection: inspect(sync_connection).get_table_names())

    assert "courses" in tables
    assert "assignments" in tables
    assert "submissions" in tables
    assert "settings" in tables

    session_factory = get_session_factory(config)
    async with session_factory() as session:
        rows = (await session.scalars(select(Setting))).all()

    settings = {row.key: json.loads(row.value) for row in rows}
    assert settings == DEFAULT_SETTINGS

    await engine.dispose()


async def test_init_database_normalizes_legacy_settings(tmp_path: Path) -> None:
    config = AppConfig(app_dir=tmp_path / "app-data")

    await init_database(config)

    session_factory = get_session_factory(config)
    async with session_factory() as session:
        llm = await session.get(Setting, "llm")
        embedding = await session.get(Setting, "embedding")
        assert llm is not None
        assert embedding is not None
        llm.value = json.dumps(
            {
                "model": "openrouter/anthropic/claude-3.5-haiku",
                "api_key": "sk-or-v1-test",
                "api_base": None,
                "max_tokens": 500,
                "temperature": 0.0,
            }
        )
        embedding.value = json.dumps(
            {
                "mode": "api",
                "local_model": "custom-local-model",
                "api_model": "openai/text-embedding-3-small",
                "api_key": "legacy-key",
            }
        )
        await session.commit()

    await init_database(config)

    async with session_factory() as session:
        llm = json.loads((await session.get(Setting, "llm")).value)
        embedding = json.loads((await session.get(Setting, "embedding")).value)

    assert llm["provider"] == "openrouter"
    assert llm["model"] == "anthropic/claude-3.5-haiku"
    assert llm["api_key"] is None
    assert llm["api_base"] == "https://openrouter.ai/api/v1"
    assert llm["max_tokens"] == 500
    assert embedding == {
        "mode": "local",
        "local_model": "custom-local-model",
    }
