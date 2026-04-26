from pathlib import Path

import httpx

from backend.api import assignments as assignments_api
from backend.api import courses as courses_api
from backend.config import AppConfig
from backend.db.models import Assignment
from backend.db.session import get_session, get_session_factory, init_database
from backend.main import app


async def test_course_assignment_upload_settings_flow(tmp_path: Path, monkeypatch) -> None:
    config = AppConfig(app_dir=tmp_path / "app-data")
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    async def fake_run_analysis(assignment_id: str) -> None:
        async with session_factory() as session:
            assignment = await session.get(Assignment, assignment_id)
            assert assignment is not None
            assignment.status = "completed"
            assignment.progress = 1.0
            await session.commit()

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    monkeypatch.setattr(assignments_api, "run_analysis", fake_run_analysis)
    app.dependency_overrides[get_session] = override_session

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            course_response = await client.post(
                "/api/courses",
                json={"name": "Test Dersi", "instructor_name": "Hoca"},
            )
            assert course_response.status_code == 201
            course_id = course_response.json()["id"]

            assignment_response = await client.post(
                f"/api/courses/{course_id}/assignments",
                json={"title": "Test Odev"},
            )
            assert assignment_response.status_code == 201
            assignment_id = assignment_response.json()["id"]

            sample = Path("ornek-odevler/yapay_zeka_original.docx")
            with sample.open("rb") as first, sample.open("rb") as second:
                upload_response = await client.post(
                    f"/api/assignments/{assignment_id}/submissions",
                    files=[
                        (
                            "files",
                            (
                                "a.docx",
                                first,
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            ),
                        ),
                        (
                            "files",
                            (
                                "b.docx",
                                second,
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            ),
                        ),
                    ],
                )
            assert upload_response.status_code == 201
            assert len(upload_response.json()["uploaded"]) == 2

            analyze_response = await client.post(f"/api/assignments/{assignment_id}/analyze")
            assert analyze_response.status_code == 202

            status_response = await client.get(f"/api/assignments/{assignment_id}/status")
            assert status_response.status_code == 200
            assert status_response.json()["status"] == "completed"

            settings_response = await client.get("/api/settings")
            assert settings_response.status_code == 200
            assert settings_response.json()["llm"]["provider"] == "openrouter"
            assert settings_response.json()["llm"]["api_key"] is None
            assert settings_response.json()["llm"]["api_key_source"] == "missing"

            update_response = await client.put(
                "/api/settings",
                json={"llm": {"model": "openai/gpt-4o-mini", "api_key": "sk-or-v1-leak"}},
            )
            assert update_response.status_code == 200
            assert update_response.json()["llm"]["api_key"] is None
    finally:
        app.dependency_overrides.clear()
