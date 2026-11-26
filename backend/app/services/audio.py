"""FFmpeg helpers: extract audio to 16 kHz mono WAV; probe duration."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from ..config import settings


def _require(binary: str) -> str:
    extra = settings.ffmpeg_path
    path = shutil.which(binary, path=os.pathsep.join(filter(None, [extra, os.environ.get("PATH", "")])))
    if not path:
        raise RuntimeError(f"Required binary not found on PATH: {binary}")
    return path


def probe_duration(path: Path) -> float:
    """Return media duration in seconds. Uses ffprobe."""
    ffprobe = _require("ffprobe")
    result = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(path),
        ],
        check=True, capture_output=True, text=True, timeout=60,
    )
    data = json.loads(result.stdout or "{}")
    return float(data.get("format", {}).get("duration", 0.0) or 0.0)


def extract_audio(input_path: Path, output_path: Path) -> Path:
    """Re-encode any input to 16kHz mono PCM WAV for whisper-style ASR."""
    ffmpeg = _require("ffmpeg")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(input_path),
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-f", "wav",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=60 * 60)
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("FFmpeg produced no output")
    return output_path
