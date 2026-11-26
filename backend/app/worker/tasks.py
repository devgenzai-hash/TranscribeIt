"""Transcription pipeline as a Celery task.

Steps: download → extract → transcribe → embed/index → persist.
Each stage updates Job.status and Job.progress so the UI can render progress.
"""
from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import settings
from ..database_sync import get_sync_db
from ..db_models import Job, JobStatus, User
from ..logging_config import configure_logging, get_logger
from ..model_engine import transcribe
from ..services import audio, downloader, vector_store
from ..services.usage import (
    record_usage_sync,
    would_exceed_after,
)
from .celery_app import celery_app

configure_logging()
log = get_logger(__name__)


def _update(db: Session, job: Job, *, status: str | None = None, progress: int | None = None) -> None:
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = max(0, min(100, progress))
    db.add(job)
    db.commit()
    db.refresh(job)


def _fail(db: Session, job: Job, message: str) -> None:
    job.status = JobStatus.FAILED.value
    job.error_message = message[:2000]
    job.completed_at = datetime.now(timezone.utc)
    db.add(job)
    db.commit()


@celery_app.task(name="app.worker.tasks.transcribe_job", bind=True, max_retries=0)
def transcribe_job(self, job_id: str) -> dict:  # noqa: ARG001 — self is Celery's
    work_dir = settings.upload_dir / "work" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)

    downloaded: Path | None = None
    audio_path: Path | None = None

    try:
        with get_sync_db() as db:
            job = db.get(Job, uuid.UUID(job_id))
            if job is None:
                log.warning("job.missing", job_id=job_id)
                return {"ok": False, "error": "Job not found"}
            user = db.get(User, job.user_id)
            if user is None:
                _fail(db, job, "Owner user not found")
                return {"ok": False, "error": "user_missing"}

            # ---- 1. Download / locate source ----
            _update(db, job, status=JobStatus.DOWNLOADING.value, progress=5)
            if job.source_type == "url":
                if not job.source_url:
                    _fail(db, job, "Missing source URL")
                    return {"ok": False}
                try:
                    downloaded = downloader.download(job.source_url, work_dir)
                except Exception as exc:
                    _fail(db, job, f"Download failed: {exc}")
                    return {"ok": False, "error": "download_failed"}
            else:
                # source_url stores the local upload path for uploads.
                downloaded = Path(job.source_url) if job.source_url else None
                if not downloaded or not downloaded.exists():
                    _fail(db, job, "Uploaded file not found")
                    return {"ok": False}

            # ---- 2. Extract audio ----
            _update(db, job, status=JobStatus.EXTRACTING.value, progress=25)
            audio_path = work_dir / "audio.wav"
            try:
                audio.extract_audio(downloaded, audio_path)
                duration = audio.probe_duration(audio_path)
            except Exception as exc:
                _fail(db, job, f"Audio extraction failed: {exc}")
                return {"ok": False, "error": "audio_failed"}

            # Re-check quota with the now-known duration.
            minutes = duration / 60.0
            exceeded, reason = would_exceed_after(user, minutes)
            if exceeded:
                _fail(db, job, reason or "Quota exceeded")
                return {"ok": False, "error": "quota_exceeded"}

            job.duration_seconds = duration
            _update(db, job, status=JobStatus.TRANSCRIBING.value, progress=40)

            # ---- 3. Transcribe ----
            try:
                result = transcribe(str(audio_path), language=job.language)
            except Exception as exc:
                _fail(db, job, f"Transcription failed: {exc}")
                return {"ok": False, "error": "transcribe_failed"}

            _update(db, job, status=JobStatus.EMBEDDING.value, progress=80)

            # ---- 4. Embed + index ----
            try:
                vector_store.index_segments(
                    user_id=user.id,
                    job_id=job.id,
                    segments=result.segments,
                    language=result.language,
                    source_url=job.source_url if job.source_type == "url" else None,
                )
            except Exception as exc:
                log.warning("vector_index.failed", job_id=job_id, error=str(exc))
                # Don't fail the job; transcription still succeeded.

            # ---- 5. Persist result + usage ----
            job.result_json = result.to_dict()
            job.status = JobStatus.COMPLETED.value
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
            db.add(job)
            record_usage_sync(
                db,
                user,
                job.id,
                minutes_used=minutes,
                source=job.submitted_via or "web",
            )
            db.commit()

            log.info("job.completed", job_id=job_id, duration=duration, segments=len(result.segments))
            return {"ok": True, "job_id": job_id}

    except Exception as exc:  # last-resort safety net
        log.exception("job.unhandled_error", job_id=job_id, error=str(exc))
        try:
            with get_sync_db() as db:
                job = db.get(Job, uuid.UUID(job_id))
                if job is not None:
                    _fail(db, job, f"Unhandled error: {exc}")
        finally:
            pass
        return {"ok": False, "error": "unhandled"}
    finally:
        # ---- 6. Cleanup ----
        try:
            shutil.rmtree(work_dir, ignore_errors=True)
            # If the source was an upload, also delete the original uploaded file.
            if downloaded is not None and downloaded.is_file():
                with get_sync_db() as db2:
                    j2 = db2.get(Job, uuid.UUID(job_id))
                    if j2 and j2.source_type == "upload":
                        try:
                            Path(j2.source_url).unlink(missing_ok=True)  # type: ignore[arg-type]
                        except OSError:
                            pass
        except Exception:
            pass
