from __future__ import annotations

import asyncio
import json
import re
import shutil
from asyncio import to_thread
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.ai.llm_client import llm_config_from_settings
from backend.api._analysis_state import has_active_analysis as _has_active_analysis
from backend.api.cleanup import delete_assignment_tree
from backend.api.schemas import AnalysisRequest, AssignmentUpdate
from backend.api.serializers import (
    serialize_analysis_run,
    serialize_assignment,
    serialize_pair,
    serialize_settings,
    serialize_submission,
)
from backend.api.reports import (
    cluster_plot_svg,
    cluster_plot_png,
    high_risk_pairs_csv,
    dendrogram_svg,
    dendrogram_png,
    pairs_csv,
    pairs_html_report,
    per_document_summary_csv,
    semantic_heatmap_png,
    semantic_heatmap_svg,
    topic_distribution_png,
    topic_distribution_svg,
    visual_table_report,
)
from backend.config import get_config
from backend.core.extraction import SUPPORTED_EXTENSIONS, extract_text, should_skip_file
from backend.core.minhash import create_minhash, serialize_minhash
from backend.core.normalize import normalize_text
from backend.core.preprocessing import clean_corpus_texts
from backend.core.sections import detect_sections
from backend.core.shingling import word_shingles
from backend.db.models import (
    AnalysisRun,
    Assignment,
    EmbeddingChunk,
    Setting,
    SimilarityPair,
    Submission,
)
from backend.db.session import get_session
from backend.pipeline.events import (
    format_sse,
    publish_assignment_event,
    subscribe_assignment_events,
    unsubscribe_assignment_events,
)
from backend.pipeline.orchestrator import run_analysis, run_analysis_batch

router = APIRouter(prefix="/api/assignments", tags=["assignments"])


@router.get("/{assignment_id}")
async def get_assignment(assignment_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    submissions = (
        await session.scalars(
            select(Submission)
            .where(Submission.assignment_id == assignment_id)
            .order_by(Submission.uploaded_at.desc())
        )
    ).all()
    latest_run = await _latest_run(session, assignment_id)
    run_count = await session.scalar(
        select(func.count(AnalysisRun.id)).where(AnalysisRun.assignment_id == assignment_id)
    )
    return {
        **serialize_assignment(
            assignment,
            submission_count=len(submissions),
            pair_count=latest_run.pair_count if latest_run else 0,
            run_count=run_count or 0,
        ),
        "submissions": [serialize_submission(submission) for submission in submissions],
    }


@router.patch("/{assignment_id}")
async def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    if payload.title is not None:
        assignment.title = payload.title.strip()
    if payload.description is not None:
        assignment.description = payload.description.strip() or None

    await session.commit()
    await session.refresh(assignment)
    return serialize_assignment(assignment)


@router.delete("/{assignment_id}", status_code=204)
async def delete_assignment(
    assignment_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    upload_dir = get_config().uploads_dir / assignment_id
    if upload_dir.exists():
        await to_thread(shutil.rmtree, upload_dir, ignore_errors=True)
    await delete_assignment_tree(session, [assignment_id])
    await session.commit()


@router.post("/{assignment_id}/submissions", status_code=201)
async def upload_submissions(
    assignment_id: str,
    files: list[UploadFile] = File(...),
    student_name: str | None = Form(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    extracted_items: list[tuple[str, str, Path, str]] = []
    for file in files:
        filename = Path(file.filename or "odev").name
        if should_skip_file(filename):
            continue
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Sadece .docx, .pdf, .pptx, .md ve .txt dosyaları yüklenebilir.",
                    "code": "unsupported_file",
                },
            )

        submission_id = str(uuid4())
        safe_name = _safe_filename(filename)
        upload_dir = get_config().uploads_dir / assignment_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{submission_id}_{safe_name}"
        content = await file.read()
        await to_thread(file_path.write_bytes, content)

        try:
            extracted_text = await to_thread(extract_text, file_path)
        except Exception as exc:
            if file_path.exists():
                file_path.unlink()
            raise HTTPException(
                status_code=400,
                detail={"error": f"Dosya okunamadı: {filename}", "code": "extraction_failed"},
            ) from exc

        extracted_items.append((submission_id, filename, file_path, extracted_text))

    if not extracted_items:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Yüklenecek geçerli dosya yok (gizli veya geçici Office dosyaları atlandı).",
                "code": "no_valid_uploads",
            },
        )

    uploaded: list[dict] = []
    cleaned_texts = clean_corpus_texts([item[3] for item in extracted_items])
    for (submission_id, filename, file_path, _), extracted_text in zip(
        extracted_items, cleaned_texts, strict=True
    ):
        normalized = normalize_text(extracted_text)
        shingles = word_shingles(normalized)
        minhash_signature = serialize_minhash(create_minhash(shingles)) if shingles else None
        sections = detect_sections(extracted_text)
        submission = Submission(
            id=submission_id,
            assignment_id=assignment_id,
            student_name=(student_name.strip() if student_name else Path(filename).stem),
            filename=filename,
            file_path=str(file_path),
            extracted_text=extracted_text,
            minhash_signature=minhash_signature,
            sections_json=json.dumps(sections, ensure_ascii=False) if sections else None,
        )
        session.add(submission)
        uploaded.append(serialize_submission(submission))

    assignment.status = "draft"
    assignment.progress = 0.0
    await session.execute(
        delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id)
    )
    await session.execute(delete(AnalysisRun).where(AnalysisRun.assignment_id == assignment_id))
    await session.commit()
    return {"uploaded": uploaded}


@router.post("/{assignment_id}/analyze", status_code=202)
async def analyze_assignment(
    assignment_id: str,
    background_tasks: BackgroundTasks,
    payload: AnalysisRequest | None = Body(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    submission_count = await session.scalar(
        select(func.count(Submission.id)).where(
            Submission.assignment_id == assignment_id,
            Submission.included_in_analysis.is_(True),
        )
    )
    if (submission_count or 0) < 2:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Analize dahil en az iki dosya gerekli.",
                "code": "not_enough_submissions",
            },
        )

    if assignment.status == "analyzing" or await _has_active_analysis(session, assignment_id):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "Bu ödev için analiz zaten çalışıyor.",
                "code": "analysis_already_running",
            },
        )

    mode = payload.mode if payload else "hybrid"
    skip_llm = (payload.skip_llm if payload else False) and mode == "hybrid"
    modes = ["hybrid", "full_ai"] if mode == "both" else [mode]
    raw_settings = serialize_settings((await session.scalars(select(Setting))).all()) or {}
    llm_config = llm_config_from_settings(raw_settings)
    if mode == "hybrid" and payload is not None and not skip_llm and not llm_config.api_key:
        raise HTTPException(
            status_code=400,
            detail={
                "error": (
                    "Hibrit AI çağrıları için LLM API key gerekli. "
                    "AI çağrılarını kapatın veya .env dosyasına API key ekleyin."
                ),
                "code": "missing_llm_api_key",
            },
        )
    if "full_ai" in modes:
        if not llm_config.api_key:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Tam AI analizi için LLM API key gerekli.",
                    "code": "missing_llm_api_key",
                },
            )

    runs = [
        AnalysisRun(
            id=str(uuid4()),
            assignment_id=assignment_id,
            mode=item,
            status="queued",
            progress=0.0,
            model=llm_config.model,
            skip_llm=skip_llm and item == "hybrid",
        )
        for item in modes
    ]
    session.add_all(runs)
    assignment.status = "analyzing"
    assignment.progress = 0.0
    await session.commit()
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
    if len(runs) == 1:
        background_tasks.add_task(
            run_analysis, assignment_id, runs[0].mode, runs[0].id, skip_llm=skip_llm
        )
    else:
        background_tasks.add_task(
            run_analysis_batch, assignment_id, [(run.mode, run.id) for run in runs]
        )
    return {
        "status": "analyzing",
        "assignment_id": assignment_id,
        "mode": mode,
        "runs": [serialize_analysis_run(run, llm_pair_count=0) for run in runs],
    }


@router.post("/{assignment_id}/pause")
async def pause_assignment_analysis(
    assignment_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    if assignment.status != "analyzing":
        raise HTTPException(
            status_code=400, detail={"error": "Analiz zaten çalışmıyor.", "code": "not_analyzing"}
        )

    running_run = await session.scalar(
        select(AnalysisRun)
        .where(AnalysisRun.assignment_id == assignment_id, AnalysisRun.status == "running")
        .order_by(AnalysisRun.created_at.desc())
    )
    assignment.status = "paused"
    if running_run:
        running_run.status = "paused"
    await session.commit()
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
    return {"status": "paused"}


@router.post("/{assignment_id}/resume")
async def resume_assignment_analysis(
    assignment_id: str,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    if assignment.status != "paused":
        raise HTTPException(
            status_code=400, detail={"error": "Analiz duraklatılmış değil.", "code": "not_paused"}
        )

    paused_run = await session.scalar(
        select(AnalysisRun)
        .where(AnalysisRun.assignment_id == assignment_id, AnalysisRun.status == "paused")
        .order_by(AnalysisRun.created_at.desc())
    )
    if paused_run is None:
        raise HTTPException(
            status_code=400,
            detail={"error": "Devam edilecek analiz oturumu bulunamadı.", "code": "no_paused_run"},
        )

    assignment.status = "analyzing"
    paused_run.status = "running"
    await session.commit()
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
    background_tasks.add_task(
        run_analysis,
        assignment_id,
        paused_run.mode,
        paused_run.id,
        skip_llm=bool(paused_run.skip_llm),
        resuming=True,
    )
    return {"status": "analyzing", "run_id": paused_run.id}


@router.post("/{assignment_id}/stop")
async def stop_assignment_analysis(
    assignment_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    if assignment.status not in ("analyzing", "paused"):
        raise HTTPException(
            status_code=400, detail={"error": "Analiz zaten çalışmıyor.", "code": "not_analyzing"}
        )

    running_run = await session.scalar(
        select(AnalysisRun)
        .where(
            AnalysisRun.assignment_id == assignment_id,
            AnalysisRun.status.in_(["running", "paused"]),
        )
        .order_by(AnalysisRun.created_at.desc())
    )
    now = datetime.now(timezone.utc)
    assignment.status = "completed"
    assignment.analyzed_at = now
    if running_run:
        running_run.status = "completed"
        running_run.completed_at = now
    await session.commit()
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
    return {"status": "completed"}


@router.post("/{assignment_id}/reset-analysis")
async def reset_assignment_analysis(
    assignment_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    if assignment.status == "analyzing" or await _has_active_analysis(session, assignment_id):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "Analiz çalışırken sıfırlama yapılamaz. Önce 'Durdur' butonuna basın.",
                "code": "analysis_in_progress",
            },
        )

    submission_ids = (
        await session.scalars(
            select(Submission.id).where(Submission.assignment_id == assignment_id)
        )
    ).all()
    await session.execute(
        delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id)
    )
    await session.execute(delete(AnalysisRun).where(AnalysisRun.assignment_id == assignment_id))
    if submission_ids:
        await session.execute(
            delete(EmbeddingChunk).where(EmbeddingChunk.submission_id.in_(submission_ids))
        )

    assignment.status = "draft"
    assignment.progress = 0.0
    assignment.analyzed_at = None
    await session.commit()
    await session.refresh(assignment)
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
    return serialize_assignment(
        assignment,
        submission_count=len(submission_ids),
        pair_count=0,
    )


@router.get("/{assignment_id}/events")
async def stream_assignment_events(
    assignment_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    initial = _assignment_status_payload(assignment)

    async def event_stream():
        queue = subscribe_assignment_events(assignment_id)
        try:
            yield format_sse("status", initial)
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25.0)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield format_sse("status", event)
        finally:
            unsubscribe_assignment_events(assignment_id, queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{assignment_id}/status")
async def get_assignment_status(
    assignment_id: str, session: AsyncSession = Depends(get_session)
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    return {
        "id": assignment.id,
        "status": assignment.status,
        "progress": assignment.progress,
        "analyzed_at": assignment.analyzed_at.isoformat() if assignment.analyzed_at else None,
    }


@router.get("/{assignment_id}/runs")
async def list_assignment_runs(
    assignment_id: str, session: AsyncSession = Depends(get_session)
) -> list[dict]:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    runs = (
        await session.scalars(
            select(AnalysisRun)
            .where(AnalysisRun.assignment_id == assignment_id)
            .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id.desc())
        )
    ).all()
    llm_counts = await _llm_pair_counts_by_run(session, [run.id for run in runs])
    return [
        serialize_analysis_run(run, llm_pair_count=llm_counts.get(run.id, 0))
        for run in runs
    ]


@router.get("/{assignment_id}/runs/compare")
async def compare_assignment_runs(
    assignment_id: str,
    left_run_id: str | None = None,
    right_run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> dict:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    left_run = await _run_for_compare(session, assignment_id, left_run_id, "hybrid")
    right_run = await _run_for_compare(session, assignment_id, right_run_id, "full_ai")
    if left_run is None or right_run is None:
        return {
            "left_run": serialize_analysis_run(left_run) if left_run else None,
            "right_run": serialize_analysis_run(right_run) if right_run else None,
            "rows": [],
            "summary": {},
        }

    left_pairs = await _pairs_for_run(session, left_run.id)
    right_pairs = await _pairs_for_run(session, right_run.id)
    rows = _compare_pairs(left_pairs, right_pairs)
    return {
        "left_run": serialize_analysis_run(left_run),
        "right_run": serialize_analysis_run(right_run),
        "rows": rows,
        "summary": {
            "total": len(rows),
            "both_suspicious": sum(1 for row in rows if row["verdict"] == "both_suspicious"),
            "left_only": sum(1 for row in rows if row["verdict"] == "left_only"),
            "right_only": sum(1 for row in rows if row["verdict"] == "right_only"),
            "both_clean": sum(1 for row in rows if row["verdict"] == "both_clean"),
        },
    }


@router.get("/{assignment_id}/pairs")
async def list_assignment_pairs(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )

    selected_run_id = run_id
    if selected_run_id is None:
        latest = await _latest_run(session, assignment_id)
        selected_run_id = latest.id if latest else None

    conditions = [SimilarityPair.assignment_id == assignment_id]
    if selected_run_id is not None:
        conditions.append(SimilarityPair.run_id == selected_run_id)
    elif await _has_runs(session, assignment_id):
        return []

    pairs = (
        await session.scalars(
            select(SimilarityPair)
            .options(
                selectinload(SimilarityPair.submission_a), selectinload(SimilarityPair.submission_b)
            )
            .where(*conditions)
            .order_by(
                SimilarityPair.flagged.desc(),
                SimilarityPair.llm_confidence.desc(),
                SimilarityPair.minhash_score.desc(),
                SimilarityPair.embedding_score.desc(),
            )
        )
    ).all()
    return [serialize_pair(pair) for pair in pairs]


@router.get("/{assignment_id}/report.csv", response_class=PlainTextResponse)
async def assignment_pairs_csv(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    content = pairs_csv([serialize_pair(pair) for pair in pairs])
    filename = _safe_filename(f"{assignment.title}-rapor.csv")
    return PlainTextResponse(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{assignment_id}/high-risk-pairs.csv", response_class=PlainTextResponse)
async def assignment_high_risk_pairs_csv(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    content = high_risk_pairs_csv([serialize_pair(pair) for pair in pairs])
    filename = _safe_filename(f"{assignment.title}-high-risk.csv")
    return PlainTextResponse(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{assignment_id}/per-document-summary.csv", response_class=PlainTextResponse)
async def assignment_per_document_summary_csv(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    content = per_document_summary_csv(
        [serialize_submission(submission) for submission in assignment.submissions],
        [serialize_pair(pair) for pair in pairs],
    )
    filename = _safe_filename(f"{assignment.title}-documents.csv")
    return PlainTextResponse(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{assignment_id}/report.html", response_class=HTMLResponse)
async def assignment_pairs_html_report(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    html = pairs_html_report(
        serialize_assignment(assignment, submission_count=len(assignment.submissions)),
        [serialize_pair(pair) for pair in pairs],
    )
    return HTMLResponse(html)


@router.get("/{assignment_id}/visuals/semantic-heatmap.svg")
async def assignment_semantic_heatmap(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    submissions = [serialize_submission(submission) for submission in assignment.submissions]
    svg = semantic_heatmap_svg(submissions, [serialize_pair(pair) for pair in pairs])
    return Response(svg, media_type="image/svg+xml")


@router.get("/{assignment_id}/visuals/semantic-heatmap.png")
async def assignment_semantic_heatmap_png(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    submissions = [serialize_submission(submission) for submission in assignment.submissions]
    png = semantic_heatmap_png(submissions, [serialize_pair(pair) for pair in pairs])
    return Response(png, media_type="image/png")


@router.get("/{assignment_id}/visuals/topic-distribution.svg")
async def assignment_topic_distribution(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, _ = await _assignment_report_data(session, assignment_id, run_id)
    svg = topic_distribution_svg(
        [serialize_submission(submission) for submission in assignment.submissions]
    )
    return Response(svg, media_type="image/svg+xml")


@router.get("/{assignment_id}/visuals/topic-distribution.png")
async def assignment_topic_distribution_png(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, _ = await _assignment_report_data(session, assignment_id, run_id)
    png = topic_distribution_png(
        [serialize_submission(submission) for submission in assignment.submissions]
    )
    return Response(png, media_type="image/png")


@router.get("/{assignment_id}/visuals/cluster-plot.svg")
async def assignment_cluster_plot(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, _ = await _assignment_report_data(session, assignment_id, run_id)
    svg = cluster_plot_svg(
        [serialize_submission(submission) for submission in assignment.submissions]
    )
    return Response(svg, media_type="image/svg+xml")


@router.get("/{assignment_id}/visuals/cluster-plot.png")
async def assignment_cluster_plot_png(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    png = cluster_plot_png(
        [serialize_submission(submission) for submission in assignment.submissions],
        [serialize_pair(pair) for pair in pairs],
    )
    return Response(png, media_type="image/png")


@router.get("/{assignment_id}/visuals/dendrogram.svg")
async def assignment_dendrogram(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, _ = await _assignment_report_data(session, assignment_id, run_id)
    svg = dendrogram_svg(
        [serialize_submission(submission) for submission in assignment.submissions]
    )
    return Response(svg, media_type="image/svg+xml")


@router.get("/{assignment_id}/visuals/dendrogram.png")
async def assignment_dendrogram_png(
    assignment_id: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    png = dendrogram_png(
        [serialize_submission(submission) for submission in assignment.submissions],
        [serialize_pair(pair) for pair in pairs],
    )
    return Response(png, media_type="image/png")


@router.get("/{assignment_id}/visuals/{visual_kind}.table.html", response_class=HTMLResponse)
async def assignment_visual_table(
    assignment_id: str,
    visual_kind: str,
    run_id: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    if visual_kind not in {
        "semantic-heatmap",
        "topic-distribution",
        "cluster-plot",
        "dendrogram",
    }:
        raise HTTPException(
            status_code=404,
            detail={"error": "Rapor tablosu bulunamadı.", "code": "table_not_found"},
        )
    assignment, pairs = await _assignment_report_data(session, assignment_id, run_id)
    html = visual_table_report(
        serialize_assignment(assignment, submission_count=len(assignment.submissions)),
        [serialize_submission(submission) for submission in assignment.submissions],
        [serialize_pair(pair) for pair in pairs],
        visual_kind,
    )
    return HTMLResponse(html)


def _assignment_status_payload(assignment: Assignment) -> dict:
    return {
        "id": assignment.id,
        "status": assignment.status,
        "progress": assignment.progress,
        "analyzed_at": assignment.analyzed_at.isoformat() if assignment.analyzed_at else None,
    }


async def _latest_run(session: AsyncSession, assignment_id: str) -> AnalysisRun | None:
    return await session.scalar(
        select(AnalysisRun)
        .where(AnalysisRun.assignment_id == assignment_id)
        .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id.desc())
    )


async def _has_runs(session: AsyncSession, assignment_id: str) -> bool:
    count = await session.scalar(
        select(func.count(AnalysisRun.id)).where(AnalysisRun.assignment_id == assignment_id)
    )
    return bool(count)


async def _llm_pair_counts_by_run(session: AsyncSession, run_ids: list[str]) -> dict[str, int]:
    if not run_ids:
        return {}
    rows = await session.execute(
        select(SimilarityPair.run_id, func.count(SimilarityPair.id))
        .where(
            SimilarityPair.run_id.in_(run_ids),
            SimilarityPair.llm_category.is_not(None),
        )
        .group_by(SimilarityPair.run_id)
    )
    return {str(run_id): int(count) for run_id, count in rows if run_id is not None}


async def _run_for_compare(
    session: AsyncSession,
    assignment_id: str,
    run_id: str | None,
    fallback_mode: str,
) -> AnalysisRun | None:
    if run_id:
        return await session.scalar(
            select(AnalysisRun).where(
                AnalysisRun.id == run_id,
                AnalysisRun.assignment_id == assignment_id,
            )
        )
    return await session.scalar(
        select(AnalysisRun)
        .where(
            AnalysisRun.assignment_id == assignment_id,
            AnalysisRun.mode == fallback_mode,
            AnalysisRun.status == "completed",
        )
        .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id.desc())
    )


async def _pairs_for_run(session: AsyncSession, run_id: str) -> list[SimilarityPair]:
    return (
        await session.scalars(
            select(SimilarityPair)
            .options(
                selectinload(SimilarityPair.submission_a), selectinload(SimilarityPair.submission_b)
            )
            .where(SimilarityPair.run_id == run_id)
        )
    ).all()


async def _assignment_report_data(
    session: AsyncSession,
    assignment_id: str,
    run_id: str | None,
) -> tuple[Assignment, list[SimilarityPair]]:
    assignment = await session.get(
        Assignment,
        assignment_id,
        options=[selectinload(Assignment.submissions)],
    )
    if assignment is None:
        raise HTTPException(
            status_code=404, detail={"error": "Ödev bulunamadı.", "code": "assignment_not_found"}
        )
    run = (
        await _latest_run(session, assignment_id)
        if run_id is None
        else await session.get(AnalysisRun, run_id)
    )
    if run is None or run.assignment_id != assignment_id:
        return assignment, []
    return assignment, await _pairs_for_run(session, run.id)


def _compare_pairs(
    left_pairs: list[SimilarityPair], right_pairs: list[SimilarityPair]
) -> list[dict]:
    left_by_key = {_submission_pair_key(pair): pair for pair in left_pairs}
    right_by_key = {_submission_pair_key(pair): pair for pair in right_pairs}
    rows: list[dict] = []
    for key in sorted(set(left_by_key) | set(right_by_key)):
        left = left_by_key.get(key)
        right = right_by_key.get(key)
        source = left or right
        if source is None:
            continue
        left_suspicious = _is_pair_suspicious(left) if left else False
        right_suspicious = _is_pair_suspicious(right) if right else False
        rows.append(
            {
                "submission_a_name": source.submission_a.student_name,
                "submission_b_name": source.submission_b.student_name,
                "left": _pair_compare_payload(left),
                "right": _pair_compare_payload(right),
                "verdict": _comparison_verdict(left_suspicious, right_suspicious),
            }
        )
    return rows


def _submission_pair_key(pair: SimilarityPair) -> tuple[str, str]:
    return tuple(sorted((pair.submission_a_id, pair.submission_b_id)))


def _pair_compare_payload(pair: SimilarityPair | None) -> dict | None:
    if pair is None:
        return None
    return {
        "pair_id": pair.id,
        "suspicious": _is_pair_suspicious(pair),
        "flagged": pair.flagged,
        "minhash_score": pair.minhash_score,
        "embedding_score": pair.embedding_score,
        "llm_category": pair.llm_category,
        "llm_confidence": pair.llm_confidence,
    }


def _is_pair_suspicious(pair: SimilarityPair) -> bool:
    if not pair.flagged and pair.llm_category in {"rastlanti", "ortak_kaynak"}:
        return False
    return (
        pair.flagged
        or pair.llm_category in {"kelime_kopya", "paraphrase"}
        or (pair.minhash_score or 0) >= 0.3
        or (pair.embedding_score or 0) >= 0.7
    )


def _comparison_verdict(left_suspicious: bool, right_suspicious: bool) -> str:
    if left_suspicious and right_suspicious:
        return "both_suspicious"
    if left_suspicious:
        return "left_only"
    if right_suspicious:
        return "right_only"
    return "both_clean"


def _safe_filename(filename: str) -> str:
    return re.sub(r"[^\w. -]", "_", filename, flags=re.UNICODE).strip() or "odev"
