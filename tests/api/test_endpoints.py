from pathlib import Path

import httpx
from sqlalchemy import func, select

import backend.ai.llm_client as llm_client_module
import backend.config as config_module
from backend.api import assignments as assignments_api
from backend.api import courses as courses_api
from backend.api import submissions as submissions_api
from backend.api import settings as settings_api
from backend.config import AppConfig
from backend.db.models import (
    AnalysisRun,
    Assignment,
    Course,
    EmbeddingChunk,
    SimilarityPair,
    Submission,
)
from backend.db.session import get_session, get_session_factory, init_database
from backend.main import app


async def _seed_analyzed_assignment(
    session_factory,
    config: AppConfig,
    *,
    course_id: str,
    assignment_id: str,
) -> tuple[str, str]:
    upload_dir = config.uploads_dir / assignment_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    first_path = upload_dir / "first.txt"
    second_path = upload_dir / "second.txt"
    first_path.write_text("ilk metin", encoding="utf-8")
    second_path.write_text("ikinci metin", encoding="utf-8")

    async with session_factory() as session:
        session.add_all(
            [
                Course(id=course_id, name=f"Course {course_id}"),
                Assignment(
                    id=assignment_id,
                    course_id=course_id,
                    title=f"Assignment {assignment_id}",
                    status="completed",
                    progress=1.0,
                ),
                Submission(
                    id=f"{assignment_id}-s1",
                    assignment_id=assignment_id,
                    student_name="A",
                    filename="first.txt",
                    file_path=str(first_path),
                    extracted_text="ilk metin",
                ),
                Submission(
                    id=f"{assignment_id}-s2",
                    assignment_id=assignment_id,
                    student_name="B",
                    filename="second.txt",
                    file_path=str(second_path),
                    extracted_text="ikinci metin",
                ),
                EmbeddingChunk(
                    submission_id=f"{assignment_id}-s1",
                    sentence_index=0,
                    sentence_text="ilk metin",
                    char_start=0,
                    char_end=8,
                    embedding=b"vector-a",
                ),
                EmbeddingChunk(
                    submission_id=f"{assignment_id}-s2",
                    sentence_index=0,
                    sentence_text="ikinci metin",
                    char_start=0,
                    char_end=11,
                    embedding=b"vector-b",
                ),
                AnalysisRun(
                    id=f"{assignment_id}-run",
                    assignment_id=assignment_id,
                    mode="hybrid",
                    status="completed",
                    progress=1.0,
                    pair_count=1,
                ),
                SimilarityPair(
                    id=f"{assignment_id}-pair",
                    assignment_id=assignment_id,
                    run_id=f"{assignment_id}-run",
                    submission_a_id=f"{assignment_id}-s1",
                    submission_b_id=f"{assignment_id}-s2",
                    minhash_score=1.0,
                    reviewed=False,
                    flagged=False,
                ),
            ]
        )
        await session.commit()

    return f"{assignment_id}-s1", f"{assignment_id}-s2"


async def _count_rows(session_factory, *models: type) -> dict[str, int]:
    async with session_factory() as session:
        return {
            model.__tablename__: await session.scalar(select(func.count()).select_from(model))
            for model in models
        }


async def test_course_assignment_upload_settings_flow(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_API_KEY",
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

    async def fake_run_analysis(
        assignment_id: str,
        mode: str = "hybrid",
        run_id: str | None = None,
        finalize_assignment: bool = True,
        skip_llm: bool = False,
        resuming: bool = False,
    ) -> bool:
        assert mode == "hybrid"
        assert run_id is not None
        assert finalize_assignment
        assert not skip_llm
        assert not resuming
        async with session_factory() as session:
            assignment = await session.get(Assignment, assignment_id)
            assert assignment is not None
            assignment.status = "completed"
            assignment.progress = 1.0
            run = await session.get(AnalysisRun, run_id)
            assert run is not None
            run.status = "completed"
            run.progress = 1.0
            await session.commit()
        return True

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    monkeypatch.setattr(settings_api, "get_config", lambda: config)
    monkeypatch.setattr(llm_client_module, "get_config", lambda: config)
    monkeypatch.setattr(assignments_api, "run_analysis", fake_run_analysis)
    model_client_api_bases: list[str] = []
    model_client_providers: list[str] = []

    class FakeOpenRouterClient:
        def __init__(self, llm_config, timeout: float = 45.0) -> None:
            model_client_api_bases.append(llm_config.api_base)
            model_client_providers.append(llm_config.provider)
            self.timeout = timeout

        async def list_models(self) -> list[dict[str, str]]:
            return [{"id": "provider/model-a", "name": "Model A"}]

    monkeypatch.setattr(settings_api, "OpenRouterClient", FakeOpenRouterClient)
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

            sample = Path("materials/sample-assignments/yapay_zeka_original.docx")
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

            hybrid_ai_response = await client.post(
                f"/api/assignments/{assignment_id}/analyze",
                json={"mode": "hybrid"},
            )
            assert hybrid_ai_response.status_code == 400
            assert hybrid_ai_response.json()["detail"]["code"] == "missing_llm_api_key"

            analyze_response = await client.post(f"/api/assignments/{assignment_id}/analyze")
            assert analyze_response.status_code == 202
            assert analyze_response.json()["runs"][0]["mode"] == "hybrid"
            assert analyze_response.json()["runs"][0]["skip_llm"] is False
            assert analyze_response.json()["runs"][0]["llm_pair_count"] == 0

            status_response = await client.get(f"/api/assignments/{assignment_id}/status")
            assert status_response.status_code == 200
            assert status_response.json()["status"] == "completed"

            runs_response = await client.get(f"/api/assignments/{assignment_id}/runs")
            assert runs_response.status_code == 200
            assert len(runs_response.json()) == 1
            assert runs_response.json()[0]["llm_pair_count"] == 0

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

            models_response = await client.get(
                "/api/settings/models",
                params={
                    "api_base": "https://example.test/custom/v1/chat/completions",
                    "provider": "custom_openai",
                },
            )
            assert models_response.status_code == 200
            assert model_client_api_bases[-1] == "https://example.test/custom/v1/chat/completions"
            assert model_client_providers[-1] == "custom_openai"
            assert models_response.json()["models_url"] == "https://example.test/custom/v1/models"
            assert models_response.json()["models"] == [
                {"id": "provider/model-a", "name": "Model A"}
            ]
    finally:
        app.dependency_overrides.clear()


async def test_upload_only_skipped_files_returns_400(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_API_KEY",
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


async def test_analyze_rejects_active_assignment(tmp_path: Path, monkeypatch) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session

    async with session_factory() as session:
        session.add_all(
            [
                Course(id="active-course", name="Course"),
                Assignment(
                    id="active-assignment",
                    course_id="active-course",
                    title="Assignment",
                    status="analyzing",
                    progress=0.25,
                ),
                Submission(
                    id="active-s1",
                    assignment_id="active-assignment",
                    student_name="A",
                    filename="a.txt",
                    file_path="a.txt",
                    extracted_text="metin a",
                ),
                Submission(
                    id="active-s2",
                    assignment_id="active-assignment",
                    student_name="B",
                    filename="b.txt",
                    file_path="b.txt",
                    extracted_text="metin b",
                ),
                AnalysisRun(
                    id="active-run",
                    assignment_id="active-assignment",
                    mode="hybrid",
                    status="running",
                    progress=0.25,
                ),
            ]
        )
        await session.commit()

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/assignments/active-assignment/analyze")
            assert response.status_code == 409
            assert response.json()["detail"]["code"] == "analysis_already_running"
    finally:
        app.dependency_overrides.clear()


async def test_delete_assignment_cleans_dependent_rows(tmp_path: Path, monkeypatch) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    try:
        await _seed_analyzed_assignment(
            session_factory,
            config,
            course_id="course-assignment-delete",
            assignment_id="assignment-delete",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete("/api/assignments/assignment-delete")
            assert response.status_code == 204

        assert not (config.uploads_dir / "assignment-delete").exists()
        counts = await _count_rows(
            session_factory,
            Course,
            Assignment,
            Submission,
            EmbeddingChunk,
            AnalysisRun,
            SimilarityPair,
        )
        assert counts == {
            "courses": 1,
            "assignments": 0,
            "submissions": 0,
            "embedding_chunks": 0,
            "analysis_runs": 0,
            "similarity_pairs": 0,
        }
    finally:
        app.dependency_overrides.clear()


async def test_delete_course_cleans_assignments_and_analysis_rows(
    tmp_path: Path, monkeypatch
) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(courses_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    try:
        await _seed_analyzed_assignment(
            session_factory,
            config,
            course_id="course-delete",
            assignment_id="course-delete-assignment",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete("/api/courses/course-delete")
            assert response.status_code == 204

        assert not (config.uploads_dir / "course-delete-assignment").exists()
        counts = await _count_rows(
            session_factory,
            Course,
            Assignment,
            Submission,
            EmbeddingChunk,
            AnalysisRun,
            SimilarityPair,
        )
        assert counts == {
            "courses": 0,
            "assignments": 0,
            "submissions": 0,
            "embedding_chunks": 0,
            "analysis_runs": 0,
            "similarity_pairs": 0,
        }
    finally:
        app.dependency_overrides.clear()


async def test_delete_submission_resets_assignment_analysis_rows(
    tmp_path: Path, monkeypatch
) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    try:
        submission_id, _ = await _seed_analyzed_assignment(
            session_factory,
            config,
            course_id="course-submission-delete",
            assignment_id="submission-delete-assignment",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete(f"/api/submissions/{submission_id}")
            assert response.status_code == 204

            assignment_response = await client.get("/api/assignments/submission-delete-assignment")
            assert assignment_response.status_code == 200
            assignment_body = assignment_response.json()
            assert assignment_body["status"] == "draft"
            assert assignment_body["progress"] == 0.0
            assert assignment_body["pair_count"] == 0
            assert assignment_body["run_count"] == 0

        assert not (config.uploads_dir / "submission-delete-assignment" / "first.txt").exists()
        counts = await _count_rows(
            session_factory,
            Assignment,
            Submission,
            EmbeddingChunk,
            AnalysisRun,
            SimilarityPair,
        )
        assert counts == {
            "assignments": 1,
            "submissions": 1,
            "embedding_chunks": 1,
            "analysis_runs": 0,
            "similarity_pairs": 0,
        }
    finally:
        app.dependency_overrides.clear()


async def test_get_submission_detail_and_download(tmp_path: Path, monkeypatch) -> None:
    for key in (
        "KOPYA_TESPIT_OPENROUTER_API_KEY",
        "KOPYA_TESPIT_LLM_API_KEY",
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

    sample = Path("materials/sample-assignments/yapay_zeka_original.docx")

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            course_response = await client.post(
                "/api/courses", json={"name": "C", "instructor_name": "X"}
            )
            cid = course_response.json()["id"]
            assignment_response = await client.post(
                f"/api/courses/{cid}/assignments", json={"title": "A"}
            )
            aid = assignment_response.json()["id"]

            with sample.open("rb") as f1, sample.open("rb") as f2:
                await client.post(
                    f"/api/assignments/{aid}/submissions",
                    files=[
                        (
                            "files",
                            (
                                "a.docx",
                                f1,
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            ),
                        ),
                        (
                            "files",
                            (
                                "b.docx",
                                f2,
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            ),
                        ),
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


async def test_toggle_submission_inclusion_blocks_analyze_when_too_few_included(
    tmp_path: Path, monkeypatch
) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key=None)
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    await init_database(config)
    session_factory = get_session_factory(config)

    async def override_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(submissions_api, "get_config", lambda: config)
    monkeypatch.setattr(assignments_api, "get_config", lambda: config)
    app.dependency_overrides[get_session] = override_session

    try:
        sub_a, sub_b = await _seed_analyzed_assignment(
            session_factory,
            config,
            course_id="course-include",
            assignment_id="include-assignment",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            ass = await client.get("/api/assignments/include-assignment")
            assert ass.status_code == 200
            for sub in ass.json()["submissions"]:
                assert sub["included_in_analysis"] is True

            patch = await client.patch(
                f"/api/submissions/{sub_a}",
                json={"included_in_analysis": False},
            )
            assert patch.status_code == 200
            assert patch.json()["included_in_analysis"] is False

            ass = await client.get("/api/assignments/include-assignment")
            subs = {s["id"]: s for s in ass.json()["submissions"]}
            assert subs[sub_a]["included_in_analysis"] is False
            assert subs[sub_b]["included_in_analysis"] is True
            assert ass.json()["pair_count"] == 1

            analyze = await client.post("/api/assignments/include-assignment/analyze")
            assert analyze.status_code == 400
            assert analyze.json()["detail"]["code"] == "not_enough_submissions"

            patch = await client.patch(
                f"/api/submissions/{sub_a}",
                json={"included_in_analysis": True},
            )
            assert patch.status_code == 200
            assert patch.json()["included_in_analysis"] is True
    finally:
        app.dependency_overrides.clear()
