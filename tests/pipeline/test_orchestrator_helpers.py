from pathlib import Path

from backend.config import AppConfig
from backend.db.session import get_session_factory, init_database
from backend.pipeline import orchestrator


def test_positive_int_preserves_small_positive_values() -> None:
    assert orchestrator._positive_int(4, 1) == 4
    assert orchestrator._positive_int(None, 5) == 5
    assert orchestrator._positive_int("bad", 7) == 7
    assert orchestrator._positive_int(0, 3) == 1


def test_pair_key_canonicalizes_order() -> None:
    assert orchestrator._pair_key("z", "a") == ("a", "z")


async def test_run_analysis_removes_lock_after_missing_assignment(
    tmp_path: Path, monkeypatch
) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data")
    await init_database(config)
    session_factory = get_session_factory(config)
    assignment_id = "missing-assignment"

    orchestrator._analysis_locks.pop(assignment_id, None)
    monkeypatch.setattr(orchestrator, "get_session_factory", lambda: session_factory)

    completed = await orchestrator.run_analysis(assignment_id)

    assert completed is False
    assert assignment_id not in orchestrator._analysis_locks
