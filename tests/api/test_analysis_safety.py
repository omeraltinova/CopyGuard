from pathlib import Path

import httpx

from backend import config as config_module
from backend.api import assignments as assignments_api
from backend.api import submissions as submissions_api
from backend.config import AppConfig
from backend.db.models import AnalysisRun, Assignment, Course, Submission
from backend.db.session import get_session, get_session_factory, init_database
from backend.main import app


async def _setup_test_db(tmp_path: Path, monkeypatch):
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data")
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    return session_factory


async def _seed_assignment_with_active_run(
    session_factory,
    *,
    assignment_id: str,
    submission_id: str,
) -> None:
    async with session_factory() as session:
        session.add_all(
            [
                Course(id=f"{assignment_id}-course", name="Course"),
                Assignment(
                    id=assignment_id,
                    course_id=f"{assignment_id}-course",
                    title="Assignment",
                    status="draft",
                    progress=0.0,
                ),
                Submission(
                    id=submission_id,
                    assignment_id=assignment_id,
                    student_name="Student",
                    filename="submission.txt",
                    file_path="submission.txt",
                    extracted_text="metin",
                ),
                AnalysisRun(
                    id=f"{assignment_id}-run",
                    assignment_id=assignment_id,
                    mode="hybrid",
                    status="queued",
                    progress=0.0,
                ),
            ]
        )
        await session.commit()


async def test_reset_analysis_rejects_queued_run(tmp_path: Path, monkeypatch) -> None:
    session_factory = await _setup_test_db(tmp_path, monkeypatch)

    try:
        await _seed_assignment_with_active_run(
            session_factory,
            assignment_id="reset-active",
            submission_id="reset-active-submission",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/assignments/reset-active/reset-analysis")

        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "analysis_in_progress"
    finally:
        app.dependency_overrides.clear()


async def test_delete_submission_rejects_active_analysis(tmp_path: Path, monkeypatch) -> None:
    session_factory = await _setup_test_db(tmp_path, monkeypatch)

    try:
        await _seed_assignment_with_active_run(
            session_factory,
            assignment_id="delete-active",
            submission_id="delete-active-submission",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete("/api/submissions/delete-active-submission")

        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "analysis_in_progress"
    finally:
        app.dependency_overrides.clear()
