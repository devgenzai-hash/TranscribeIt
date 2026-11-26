"""Subtitle/transcript export formats: SRT, VTT, plain TXT, JSON."""
from __future__ import annotations

import json
from typing import Iterable

from ..model_engine import Segment, TranscriptionResult


def _fmt_timestamp(seconds: float, sep: str = ",") -> str:
    if seconds < 0:
        seconds = 0
    ms_total = int(round(seconds * 1000))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{ms:03d}"


def to_srt(segments: Iterable[Segment]) -> str:
    lines: list[str] = []
    for i, seg in enumerate(segments, start=1):
        lines.append(str(i))
        lines.append(f"{_fmt_timestamp(seg.start, ',')} --> {_fmt_timestamp(seg.end, ',')}")
        prefix = f"[{seg.speaker}] " if seg.speaker else ""
        lines.append(f"{prefix}{seg.text}".strip())
        lines.append("")
    return "\n".join(lines)


def to_vtt(segments: Iterable[Segment]) -> str:
    lines: list[str] = ["WEBVTT", ""]
    for seg in segments:
        lines.append(f"{_fmt_timestamp(seg.start, '.')} --> {_fmt_timestamp(seg.end, '.')}")
        prefix = f"<v {seg.speaker}>" if seg.speaker else ""
        lines.append(f"{prefix}{seg.text}".strip())
        lines.append("")
    return "\n".join(lines)


def to_txt(result: TranscriptionResult) -> str:
    if result.full_text:
        return result.full_text
    return "\n".join(s.text for s in result.segments)


def to_json(result: TranscriptionResult) -> str:
    return json.dumps(result.to_dict(), ensure_ascii=False, indent=2)


def render(result: TranscriptionResult, fmt: str) -> tuple[str, str, str]:
    """Returns (content, media_type, extension)."""
    fmt = fmt.lower()
    if fmt == "srt":
        return to_srt(result.segments), "application/x-subrip", "srt"
    if fmt == "vtt":
        return to_vtt(result.segments), "text/vtt", "vtt"
    if fmt == "txt":
        return to_txt(result), "text/plain; charset=utf-8", "txt"
    if fmt == "json":
        return to_json(result), "application/json", "json"
    raise ValueError(f"Unsupported export format: {fmt}")
