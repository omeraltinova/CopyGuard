from pathlib import Path

import httpx

import backend.ai.llm_client as llm_client_module
import backend.config as config_module
from backend.api import assignments as assignments_api
from backend.api import courses as courses_api
from backend.api import submissions as submissions_api
from backend.api import settings as settings_api
from backend.config import AppConfig
from backend.db.models import Assignment
from backend.db.session import get_session, get_session_factory, init_database
from backend.main import app


async def test_course_assignment_upload_settings_flow(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_MODEL",
        "KOPYA_TESPIT_LLM_API_BASE",
        "KOPYA_TESPIT_LLM_MAX_TOKENS",
        "KOPYA_TESPIT_LLM_TEMPERATURE",
        "KOPYA_TESPIT_LLM_MAX_RETRIES",
        "KOPYA_TESPIT_LLM_RETRY_BASE_SECONDS",
        "KOPYA_TESPIT_LLM_RETRY_MAX_SECONDS",
        "KOPYA_TESPIT_LLM_REQUEST_DELAY_SECONDS",
        "KOPYA_TESPIT_LLM_FULL_AI_MAX_CHARS_PER_SUBMISSION",
        "KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)

    # Proje .env + ortam; testte yalnızca yalıtılmış örnek (Pydantic .env yüklemesini kapat)
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    async def fake_run_analysis(assignment_id: str, mode: str = "hybrid", run_id: str | None = None) -> bool:
        assert mode == "hybrid"
        assert run_id is not None
        async with session_factory() as session:
            assignment = await session.get(Assignment, assignment_id)
            assert assignment is not None
            assignment.status = "completed"
            assignment.progress = 1.0
            await session.commit()
        return True

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    monkeypatch.setattr(settings_api, "get_config", lambda: config)
    monkeypatch.setattr(llm_client_module, "get_config", lambda: config)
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
            assert analyze_response.json()["runs"][0]["mode"] == "hybrid"

            status_response = await client.get(f"/api/assignments/{assignment_id}/status")
            assert status_response.status_code == 200
            assert status_response.json()["status"] == "completed"

            runs_response = await client.get(f"/api/assignments/{assignment_id}/runs")
            assert runs_response.status_code == 200
            assert len(runs_response.json()) == 1

            reset_response = await client.post(f"/api/assignments/{assignment_id}/reset-analysis")
            assert reset_response.status_code == 200
            assert reset_response.json()["status"] == "draft"
            assert reset_response.json()["progress"] == 0.0
            assert reset_response.json()["pair_count"] == 0

            reset_status_response = await client.get(f"/api/assignments/{assignment_id}/status")
            assert reset_status_response.status_code == 200
            assert reset_status_response.json()["status"] == "draft"

            full_ai_response = await client.post(
                f"/api/assignments/{assignment_id}/analyze",
                json={"mode": "full_ai"},
            )
            assert full_ai_response.status_code == 400
            assert full_ai_response.json()["detail"]["code"] == "missing_llm_api_key"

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


async def test_upload_only_skipped_files_returns_400(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_MODEL",
        "KOPYA_TESPIT_LLM_API_BASE",
        "KOPYA_TESPIT_LLM_MAX_TOKENS",
        "KOPYA_TESPIT_LLM_TEMPERATURE",
        "KOPYA_TESPIT_LLM_MAX_RETRIES",
        "KOPYA_TESPIT_LLM_RETRY_BASE_SECONDS",
        "KOPYA_TESPIT_LLM_RETRY_MAX_SECONDS",
        "KOPYA_TESPIT_LLM_REQUEST_DELAY_SECONDS",
        "KOPYA_TESPIT_LLM_FULL_AI_MAX_CHARS_PER_SUBMISSION",
        "KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)

    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            course_response = await client.post(
                "/api/courses",
                json={"name": "Test", "instructor_name": "X"},
            )
            assignment_response = await client.post(
                f"/api/courses/{course_response.json()['id']}/assignments",
                json={"title": "Ödev"},
            )
            assignment_id = assignment_response.json()["id"]

            upload_response = await client.post(
                f"/api/assignments/{assignment_id}/submissions",
                files=[
                    (
                        "files",
                        ("~$temp.docx", b"", "application/octet-stream"),
                    ),
                ],
            )
            assert upload_response.status_code == 400
            assert upload_response.json()["detail"]["code"] == "no_valid_uploads"
    finally:
        app.dependency_overrides.clear()


async def test_get_submission_detail_and_download(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_MODEL",
        "KOPYA_TESPIT_LLM_API_BASE",
        "KOPYA_TESPIT_LLM_MAX_TOKENS",
        "KOPYA_TESPIT_LLM_TEMPERATURE",
        "KOPYA_TESPIT_LLM_MAX_RETRIES",
        "KOPYA_TESPIT_LLM_RETRY_BASE_SECONDS",
        "KOPYA_TESPIT_LLM_RETRY_MAX_SECONDS",
        "KOPYA_TESPIT_LLM_REQUEST_DELAY_SECONDS",
        "KOPYA_TESPIT_LLM_FULL_AI_MAX_CHARS_PER_SUBMISSION",
        "KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)

    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    sample = Path("ornek-odevler/yapay_zeka_original.docx")

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            course_response = await client.post("/api/courses", json={"name": "C", "instructor_name": "X"})
            cid = course_response.json()["id"]
            assignment_response = await client.post(f"/api/courses/{cid}/assignments", json={"title": "A"})
            aid = assignment_response.json()["id"]

            with sample.open("rb") as f1, sample.open("rb") as f2:
                await client.post(
                    f"/api/assignments/{aid}/submissions",
                    files=[
                        ("files", ("a.docx", f1, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                        ("files", ("b.docx", f2, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                    ],
                )

            ass = await client.get(f"/api/assignments/{aid}")
            subs = ass.json()["submissions"]
            assert len(subs) >= 1
            sid = subs[0]["id"]

            detail = await client.get(f"/api/submissions/{sid}")
            assert detail.status_code == 200
            body = detail.json()
            assert "extracted_text" in body
            assert isinstance(body["extracted_text"], str)

            dl = await client.get(f"/api/submissions/{sid}/download")
            assert dl.status_code == 200
            assert len(dl.content) > 0
    finally:
        app.dependency_overrides.clear()
