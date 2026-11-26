"""Media downloader: yt-dlp for social platforms, custom resolvers for cloud share links,
httpx for direct URLs. Also validates URLs to mitigate SSRF against private networks.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx

from ..logging_config import get_logger

logger = get_logger(__name__)

_MAX_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB hard cap
_CHUNK = 1024 * 1024  # 1 MB


# ---- URL safety ---------------------------------------------------------


def _is_private_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return True  # unresolvable → treat as unsafe
    for info in infos:
        ip = info[4][0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
        ):
            return True
    return False


def assert_safe_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme!r}")
    host = parsed.hostname
    if not host:
        raise ValueError("URL has no host")
    if _is_private_host(host):
        raise ValueError("URL resolves to a private or reserved network address")


# ---- Source detection ---------------------------------------------------

_YT_DLP_HOSTS = (
    "youtube.com", "youtu.be", "instagram.com", "reddit.com", "v.redd.it",
    "twitter.com", "x.com", "tiktok.com", "vimeo.com", "facebook.com", "fb.watch",
    "dailymotion.com", "twitch.tv", "soundcloud.com",
)


def _host_matches(host: str, suffixes: tuple[str, ...]) -> bool:
    h = host.lower().lstrip(".")
    return any(h == s or h.endswith("." + s) for s in suffixes)


def _classify(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return "unknown"
    if "drive.google.com" in host:
        return "gdrive"
    if "dropbox.com" in host:
        return "dropbox"
    if "1drv.ms" in host or "onedrive.live.com" in host or "sharepoint.com" in host:
        return "onedrive"
    if _host_matches(host, _YT_DLP_HOSTS):
        return "ytdlp"
    return "direct"


# ---- Cloud share URL resolvers -----------------------------------------


def _gdrive_direct_url(url: str) -> str:
    m = re.search(r"/file/d/([^/]+)", url) or re.search(r"[?&]id=([^&]+)", url)
    if not m:
        raise ValueError("Could not parse Google Drive file ID from URL")
    return f"https://drive.google.com/uc?export=download&id={m.group(1)}"


def _dropbox_direct_url(url: str) -> str:
    p = urlparse(url)
    q = parse_qs(p.query)
    q["dl"] = ["1"]
    new_query = "&".join(f"{k}={v[0]}" for k, v in q.items())
    return p._replace(query=new_query).geturl()


def _onedrive_direct_url(url: str) -> str:
    # Naive: append ?download=1; production should follow redirects.
    sep = "&" if urlparse(url).query else "?"
    return f"{url}{sep}download=1"


# ---- Download orchestrator ---------------------------------------------


def download(url: str, dest_dir: Path) -> Path:
    """Download a media URL into `dest_dir`. Returns the downloaded file path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    kind = _classify(url)
    logger.info("download.start", url=url, kind=kind)

    if kind == "ytdlp":
        return _download_ytdlp(url, dest_dir)

    if kind == "gdrive":
        resolved = _gdrive_direct_url(url)
    elif kind == "dropbox":
        resolved = _dropbox_direct_url(url)
    elif kind == "onedrive":
        resolved = _onedrive_direct_url(url)
    else:
        resolved = url

    assert_safe_url(resolved)
    return _download_http(resolved, dest_dir)


def _download_ytdlp(url: str, dest_dir: Path) -> Path:
    # Lazy import — yt-dlp is heavy.
    import yt_dlp

    out_tmpl = str(dest_dir / "%(id)s.%(ext)s")
    ydl_opts = {
        "outtmpl": out_tmpl,
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "max_filesize": _MAX_BYTES,
        "retries": 3,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filepath = ydl.prepare_filename(info)
    path = Path(filepath)
    if not path.exists():
        raise RuntimeError(f"yt-dlp finished but file is missing: {path}")
    return path


def _filename_from_response(resp: httpx.Response, fallback: str) -> str:
    cd = resp.headers.get("content-disposition", "")
    m = re.search(r'filename="?([^"]+)"?', cd)
    if m:
        return Path(m.group(1)).name  # strip any path components
    path = Path(urlparse(str(resp.url)).path).name
    return path or fallback


def _download_http(url: str, dest_dir: Path) -> Path:
    with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(60.0, connect=15.0)) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            # Re-validate any redirect target.
            assert_safe_url(str(resp.url))

            total = int(resp.headers.get("content-length", 0) or 0)
            if total and total > _MAX_BYTES:
                raise ValueError(f"Refusing to download {total} bytes (limit {_MAX_BYTES})")

            name = _filename_from_response(resp, fallback="media.bin")
            target = dest_dir / name
            written = 0
            with target.open("wb") as f:
                for chunk in resp.iter_bytes(_CHUNK):
                    written += len(chunk)
                    if written > _MAX_BYTES:
                        f.close()
                        target.unlink(missing_ok=True)
                        raise ValueError("Download exceeded maximum size")
                    f.write(chunk)
    return target
