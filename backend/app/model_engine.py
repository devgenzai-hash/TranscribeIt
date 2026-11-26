"""
MODEL ENGINE — Transcription
============================
This is the ONLY file in the application that knows about transcription models.
The rest of the app calls `transcribe()` and gets a `TranscriptionResult` back.

To swap models, replace the body of `transcribe()`. Keep the signature and the
return type intact — they are the public contract.

Default implementation: faster-whisper (local, CPU-friendly, no API key needed).
Alternative implementations are provided as commented blocks below.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from threading import Lock

# ============================================================
# OUTPUT FORMAT — do not change. Public contract.
# ============================================================


@dataclass
class Segment:
    text: str
    start: float
    end: float
    speaker: str | None = None
    confidence: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TranscriptionResult:
    segments: list[Segment] = field(default_factory=list)
    full_text: str = ""
    language: str = ""
    duration_seconds: float = 0.0

    def to_dict(self) -> dict:
        return {
            "segments": [s.to_dict() for s in self.segments],
            "full_text": self.full_text,
            "language": self.language,
            "duration_seconds": self.duration_seconds,
        }


# ============================================================
# MODEL IMPLEMENTATION — edit this section to swap engines.
# ============================================================

_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

_model = None
_model_lock = Lock()


def _get_model():
    """Lazy-load the faster-whisper model (thread-safe, one-time)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from faster_whisper import WhisperModel  # local import to keep startup fast

                _model = WhisperModel(
                    _MODEL_SIZE, device=_DEVICE, compute_type=_COMPUTE_TYPE
                )
    return _model


def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
    """Transcribe an audio file and return a normalized `TranscriptionResult`.

    Args:
        audio_path: Path to a local audio file (any format ffmpeg can read).
        language: ISO-639-1 code (e.g. "en"). `None` enables auto-detect.
    """
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    model = _get_model()
    segments_iter, info = model.transcribe(
        audio_path,
        language=language,
        beam_size=5,
        vad_filter=True,
    )

    segments: list[Segment] = []
    full_text_parts: list[str] = []
    for seg in segments_iter:
        text = (seg.text or "").strip()
        if not text:
            continue
        segments.append(
            Segment(
                text=text,
                start=float(seg.start or 0.0),
                end=float(seg.end or 0.0),
                speaker=None,  # diarization not enabled by default
                confidence=float(seg.avg_logprob) if seg.avg_logprob is not None else None,
            )
        )
        full_text_parts.append(text)

    return TranscriptionResult(
        segments=segments,
        full_text=" ".join(full_text_parts).strip(),
        language=getattr(info, "language", "") or "",
        duration_seconds=float(getattr(info, "duration", 0.0) or 0.0),
    )


# ============================================================
# ALTERNATIVE: OpenAI Whisper API
# ============================================================
# import os
# from openai import OpenAI
# _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#
# def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
#     with open(audio_path, "rb") as audio_file:
#         resp = _client.audio.transcriptions.create(
#             model="whisper-1",
#             file=audio_file,
#             response_format="verbose_json",
#             timestamp_granularities=["segment"],
#             language=language,
#         )
#     segments = [
#         Segment(text=s.text.strip(), start=s.start, end=s.end,
#                 confidence=getattr(s, "avg_logprob", None))
#         for s in resp.segments
#     ]
#     return TranscriptionResult(
#         segments=segments, full_text=resp.text,
#         language=resp.language, duration_seconds=resp.duration,
#     )

# ============================================================
# ALTERNATIVE: Speaker diarization with pyannote + faster-whisper
# ============================================================
# Requires `pyannote.audio` and a HuggingFace token with access to
# pyannote/speaker-diarization-3.1. Wrap your transcribe() call with the
# diarization pipeline and assign `speaker` per segment by midpoint overlap.
