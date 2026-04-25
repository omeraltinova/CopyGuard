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
