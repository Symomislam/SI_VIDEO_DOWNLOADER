import asyncio
from typing import Any

from services.downloader.link_validator import validate_video_url
from services.downloader.platform_detector import detect_platform

class MediaInfoError(RuntimeError):
    pass

def _extract(url: str) -> dict[str, Any]:
    try:
        import yt_dlp
    except ImportError as exc:
        raise MediaInfoError(
            "yt-dlp is not installed. Install it with: pip install yt-dlp"
        ) from exc

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 25,
        "extract_flat": False,
        "ignoreerrors": False,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise MediaInfoError(f"Could not read media information: {exc}") from exc

    if not isinstance(info, dict):
        raise MediaInfoError("The source did not return valid media information.")

    if info.get("_type") in ("playlist", "multi_video"):
        raise MediaInfoError("Playlist links are not supported in this stage.")

    formats = []
    seen = set()

    for item in info.get("formats") or []:
        if not isinstance(item, dict):
            continue

        height = item.get("height")
        ext = item.get("ext")
        has_video = item.get("vcodec") not in (None, "none")
        has_audio = item.get("acodec") not in (None, "none")

        if not has_video:
            continue

        format_id = str(item.get("format_id") or "").strip()
        key = (
            format_id, height, ext, has_audio
        ) if format_id else (height, ext, has_audio)

        if key in seen:
            continue
        seen.add(key)

        formats.append({
            "format_id": str(item.get("format_id") or ""),
            "height": height,
            "ext": str(ext or ""),
            "has_audio": has_audio,
            "filesize": item.get("filesize") or item.get("filesize_approx"),
        })

    return {
        "title": str(info.get("title") or "Untitled")[:300],
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "uploader": str(info.get("uploader") or "")[:150],
        "webpage_url": info.get("webpage_url") or url,
        "platform": detect_platform(url),
        "formats": formats,
        "filesize": info.get("filesize") or info.get("filesize_approx"),
        "extractor": str(info.get("extractor_key") or ""),
    }

async def extract_media_info(url: str) -> dict[str, Any]:
    safe_url = validate_video_url(url)
    return await asyncio.to_thread(_extract, safe_url)
