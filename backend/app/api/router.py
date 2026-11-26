"""Transcription endpoints: submit URL or file, list and fetch jobs, export."""
from __future__ import annotations

import secrets
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import CurrentUser, get_current_user
from ..config import settings
from ..database import get_db
from ..db_models import Job, JobStatus
from ..model_engine import Segment, TranscriptionResult
from ..services import subtitles
from ..services.usage import check_quota, quota_for
from .schemas import JobListOut, JobOut, TranscribeURLRequest, UsageOut

router = APIRouter(prefix="/api/v1", tags=["transcription"])

# Whitelist of media extensions we accept on upload.
_ALLOWED_EXT = {
    # video
    ".mp4", ".mkv", ".avi", ".webm", ".mov", ".flv", ".wmv", ".m4v", ".3gp", ".ogv", ".ts",
    # audio
    ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".amr", ".aiff",
}


def _job_to_out(job: Job, include_result: bool = False) -> JobOut:
    data = JobOut.model_validate(job)
    if include_result:
        data = data.model_copy(update={"result": job.result_json})
    return data


def _submitted_via(request: Request) -> str:
    return "api" if request.headers.get("x-api-key") else "web"


def _enqueue_job(job_id: uuid.UUID) -> None:
    # Late import — Celery requires its broker, but importing here keeps the
    # module importable in tests that mock the worker.
    from ..worker.tasks import transcribe_job

    transcribe_job.delay(str(job_id))


def _safe_upload_path(filename: str) -> Path:
    # Strip any path components and replace risky chars; add a random token to
    # prevent collisions and guessing.
    base = Path(filename).name
    stem = Path(base).stem[:80] or "upload"
    ext = Path(base).suffix.lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension: {ext or '(none)'}",
        )
    safe_stem = "".join(c for c in stem if c.isalnum() or c in ("-", "_"))
    token = secrets.token_hex(8)
    return settings.upload_dir / f"{safe_stem}_{token}{ext}"


# ---- Submission ---------------------------------------------------------


@router.post("/transcribe", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
async def submit_url(
    body: TranscribeURLRequest,
    request: Request,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JobOut:
    ok, reason = check_quota(user)
    if not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"error": "quota_exceeded", "message": reason})

    job = Job(
        user_id=user.id,
        status=JobStatus.QUEUED.value,
        source_type="url",
        source_url=str(body.url),
        language=body.language,
        submitted_via=_submitted_via(request),
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    _enqueue_job(job.id)
    return _job_to_out(job)


@router.post(
    "/transcribe/upload", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED
)
async def submit_upload(
    request: Request,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    language: Annotated[str | None, Form()] = None,
    diarize: Annotated[bool, Form()] = False,  # noqa: ARG001 — accepted for future use
) -> JobOut:
    ok, reason = check_quota(user)
    if not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"error": "quota_exceeded", "message": reason})

    if not file.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Missing filename")

    target = _safe_upload_path(file.filename)
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    written = 0
    chunk = 1024 * 1024
    with target.open("wb") as f:
        while True:
            data = await file.read(chunk)
            if not data:
                break
            written += len(data)
            if written > max_bytes:
                f.close()
                target.unlink(missing_ok=True)
                raise HTTPException(
                    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"Upload exceeds {settings.max_upload_size_mb} MB limit",
                )
            f.write(data)

    job = Job(
        user_id=user.id,
        status=JobStatus.QUEUED.value,
        source_type="upload",
        source_url=str(target),  # local path; never exposed to other users
        original_filename=Path(file.filename).name,
        language=language,
        submitted_via=_submitted_via(request),
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    _enqueue_job(job.id)
    return _job_to_out(job)


# ---- Retrieval ----------------------------------------------------------


async def _get_owned_job(db: AsyncSession, user, job_id: uuid.UUID) -> Job:
    job = await db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.get("/jobs", response_model=JobListOut)
async def list_jobs(
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> JobListOut:
    offset = (page - 1) * page_size
    total = (
        await db.execute(
            select(func.count(Job.id)).where(Job.user_id == user.id)
        )
    ).scalar_one()
    stmt = (
        select(Job)
        .where(Job.user_id == user.id)
        .order_by(Job.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = (await db.execute(stmt)).scalars().all()
    return JobListOut(
        items=[_job_to_out(j) for j in items],
        total=int(total or 0),
        page=page,
        page_size=page_size,
    )


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(
    job_id: uuid.UUID,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JobOut:
    job = await _get_owned_job(db, user, job_id)
    return _job_to_out(job, include_result=True)


@router.get("/jobs/{job_id}/export")
async def export_job(
    job_id: uuid.UUID,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    format: str = Query("srt", pattern="^(srt|vtt|txt|json)$"),
) -> Response:
    job = await _get_owned_job(db, user, job_id)
    if job.status != JobStatus.COMPLETED.value or not job.result_json:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Job not completed")

    raw = job.result_json
    result = TranscriptionResult(
        segments=[Segment(**s) for s in raw.get("segments", [])],
        full_text=raw.get("full_text", ""),
        language=raw.get("language", ""),
        duration_seconds=float(raw.get("duration_seconds", 0.0)),
    )
    content, media_type, ext = subtitles.render(result, format)
    return Response(
        content=content.encode("utf-8"),
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="transcript_{job_id}.{ext}"'
        },
    )


@router.get("/usage", response_model=UsageOut)
async def get_usage(user: CurrentUser) -> UsageOut:
    q = quota_for(user)
    return UsageOut(
        transcriptions_used=q.transcriptions_used,
        transcriptions_limit=q.transcriptions_limit,
        minutes_used=q.minutes_used,
        minutes_limit=q.minutes_limit,
    )
