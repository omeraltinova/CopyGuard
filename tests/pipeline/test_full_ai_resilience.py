from copy import deepcopy
from pathlib import Path

from sqlalchemy import func, select

from backend import config as config_module
from backend.ai import llm_client
from backend.ai.llm_judge import LLMJudgeResult
from backend.config import AppConfig
from backend.db.models import AnalysisRun, Assignment, Course, SimilarityPair, Submission
from backend.db.session import get_session_factory, init_database
from backend.pipeline import orchestrator


def _patch_config(monkeypatch, config: AppConfig) -> None:
    monkeypatch.setattr(config_module, "get_config", lambda: config)
    monkeypatch.setattr(llm_client, "get_config", lambda: config)
    monkeypatch.setattr(orchestrator, "get_config", lambda: config)


async def _seed_full_ai_assignment(
    session_factory,
    *,
    assignment_id: str,
    run_id: str,
    submission_ids: tuple[str, ...],
) -> None:
    async with session_factory() as session:
        session.add(Course(id=f"{assignment_id}-course", name="Course"))
        session.add(
            Assignment(
                id=assignment_id,
                course_id=f"{assignment_id}-course",
                title="Assignment",
                status="analyzing",
                progress=0.05,
            )
        )
        session.add(
            AnalysisRun(
                id=run_id,
                assignment_id=assignment_id,
                mode="full_ai",
                status="running",
                progress=0.05,
            )
        )
        session.add_all(
            [
                Submission(
                    id=submission_id,
                    assignment_id=assignment_id,
                    student_name=f"Student {index}",
                    filename=f"{submission_id}.txt",
                    file_path=f"{submission_id}.txt",
                    extracted_text=f"Submission text {index}",
                )
                for index, submission_id in enumerate(submission_ids, start=1)
            ]
        )
        await session.commit()


async def _full_ai_inputs(session, assignment_id: str, run_id: str):
    assignment = await session.get(Assignment, assignment_id)
    run = await session.get(AnalysisRun, run_id)
    submissions = (
        await session.scalars(
            select(Submission)
            .where(Submission.assignment_id == assignment_id)
            .order_by(Submission.id)
        )
    ).all()
    settings = await orchestrator._load_settings(session)
    effective = deepcopy(config_module.resolve_settings_effective(settings))
    effective["llm"]["full_ai_concurrency"] = 1
    assert assignment is not None
    assert run is not None
    return assignment, run, submissions, settings, effective


async def test_full_ai_skips_transient_pair_error_and_continues(
    tmp_path: Path, monkeypatch
) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key="test-key")
    _patch_config(monkeypatch, config)
    await init_database(config)
    session_factory = get_session_factory(config)
    await _seed_full_ai_assignment(
        session_factory,
        assignment_id="full-ai-resilience",
        run_id="full-ai-resilience-run",
        submission_ids=("a", "b", "c"),
    )

    calls = 0

    async def fake_judge_full_pair(**_kwargs) -> LLMJudgeResult:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("temporary timeout")
        return LLMJudgeResult(
            category="rastlanti",
            confidence=0.1,
            explanation="Benzerlik yok.",
        )

    monkeypatch.setattr(orchestrator, "judge_full_pair", fake_judge_full_pair)

    async with session_factory() as session:
        assignment, run, submissions, settings, effective = await _full_ai_inputs(
            session, "full-ai-resilience", "full-ai-resilience-run"
        )

        completed = await orchestrator._run_full_ai_analysis(
            session=session,
            assignment=assignment,
            assignment_id=assignment.id,
            run=run,
            submissions=submissions,
            settings=settings,
            effective=effective,
        )

        await session.refresh(run)
        stored_pairs = await session.scalar(
            select(func.count()).select_from(SimilarityPair).where(SimilarityPair.run_id == run.id)
        )

    assert completed is True
    assert calls == 3
    assert stored_pairs == 2
    assert run.status == "completed"
    assert run.pair_count == 3
    assert run.error_message is not None
    assert "Bazı çiftler hata nedeniyle atlandı" in run.error_message


async def test_full_ai_resume_uses_canonical_pair_keys(tmp_path: Path, monkeypatch) -> None:
    config = AppConfig(_env_file=(), app_dir=tmp_path / "app-data", openrouter_api_key="test-key")
    _patch_config(monkeypatch, config)
    await init_database(config)
    session_factory = get_session_factory(config)
    await _seed_full_ai_assignment(
        session_factory,
        assignment_id="full-ai-resume",
        run_id="full-ai-resume-run",
        submission_ids=("z", "a"),
    )

    async with session_factory() as session:
        session.add(
            SimilarityPair(
                id="existing-pair",
                assignment_id="full-ai-resume",
                run_id="full-ai-resume-run",
                submission_a_id="a",
                submission_b_id="z",
                llm_category="rastlanti",
                llm_confidence=0.1,
                llm_explanation="Önceden işlendi.",
            )
        )
        await session.commit()

    async def fail_if_called(**_kwargs) -> LLMJudgeResult:
        raise AssertionError("resume should not reprocess an already stored pair")

    monkeypatch.setattr(orchestrator, "judge_full_pair", fail_if_called)

    async with session_factory() as session:
        assignment, run, submissions, settings, effective = await _full_ai_inputs(
            session, "full-ai-resume", "full-ai-resume-run"
        )
        submissions = list(reversed(submissions))

        completed = await orchestrator._run_full_ai_analysis(
            session=session,
            assignment=assignment,
            assignment_id=assignment.id,
            run=run,
            submissions=submissions,
            settings=settings,
            effective=effective,
            resuming=True,
        )

        await session.refresh(run)
        stored_pairs = await session.scalar(
            select(func.count()).select_from(SimilarityPair).where(SimilarityPair.run_id == run.id)
        )

    assert completed is True
    assert stored_pairs == 1
    assert run.status == "completed"
    assert run.pair_count == 1
