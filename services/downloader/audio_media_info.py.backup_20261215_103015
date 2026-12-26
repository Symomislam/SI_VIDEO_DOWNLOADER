"""SI VIDEO DOWNLOADER - dedicated audio media analyzer."""

import asyncio
from typing import Any

from services.downloader.link_validator import validate_video_url
from services.downloader.platform_detector import detect_platform


class AudioMediaInfoError(RuntimeError):
    """Raised when audio information cannot be extracted."""


def _positive_number(value):
    try:
        number = float(value)
        return number if number > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _positive_size(value):
    number = _positive_number(value)
    return int(number) if number is not None else None


def _normalize_audio_info(info: dict[str, Any], url: str) -> dict[str, Any]:
    if not isinstance(info, dict):
        raise AudioMediaInfoError("Invalid media information received.")

    if info.get("_type") in ("playlist", "multi_video"):
        raise AudioMediaInfoError("Playlist links are not supported.")

    audio_formats = []
    seen = set()

    for item in info.get("formats") or []:
        if not isinstance(item, dict):
            continue

        format_id = str(item.get("format_id") or "").strip()
        acodec = str(item.get("acodec") or "").strip()
        vcodec = str(item.get("vcodec") or "").strip()

        if not format_id or acodec.lower() in ("", "none"):
            continue

        has_video = vcodec.lower() not in ("", "none")
        ext = str(item.get("ext") or "").strip().lower()
        abr = _positive_number(item.get("abr"))
        tbr = _positive_number(item.get("tbr"))
        bitrate = abr or tbr

        filesize = (
            _positive_size(item.get("filesize"))
            or _positive_size(item.get("filesize_approx"))
        )

        key = (format_id, acodec, ext, has_video)
        if key in seen:
            continue
        seen.add(key)

        audio_formats.append({
            "format_id": format_id,
            "acodec": acodec,
            "vcodec": vcodec or "none",
            "ext": ext or "unknown",
            "abr": round(abr) if abr else None,
            "tbr": round(tbr) if tbr else None,
            "bitrate": round(bitrate) if bitrate else None,
            "filesize": filesize,
            "has_audio": True,
            "has_video": has_video,
        })

    if not audio_formats:
        raise AudioMediaInfoError("No supported audio stream was found.")

    duration = _positive_number(info.get("duration"))
    duration = int(duration) if duration is not None else None

    platform_data = detect_platform(url)
    if isinstance(platform_data, dict):
        platform_key = str(platform_data.get("key") or "other")
        platform_name = str(platform_data.get("name") or "Other")
    else:
        platform_key = str(platform_data or "other")
        platform_name = platform_key.title()

    return {
        "title": str(info.get("title") or "Untitled")[:300],
        "thumbnail": info.get("thumbnail"),
        "duration": duration,
        "uploader": str(info.get("uploader") or "")[:150],
        "webpage_url": info.get("webpage_url") or url,
        "platform": platform_key,
        "platform_name": platform_name,
        "extractor": str(info.get("extractor_key") or ""),
        "filesize": (
            _positive_size(info.get("filesize"))
            or _positive_size(info.get("filesize_approx"))
        ),
        "formats": audio_formats,
        "audio_format_count": len(audio_formats),
    }


def _extract_audio_info(url: str) -> dict[str, Any]:
    try:
        import yt_dlp
    except ImportError as exc:
        raise AudioMediaInfoError(
            "yt-dlp is not installed."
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
        raise AudioMediaInfoError(
            f"Could not analyze audio source: {str(exc)[:400]}"
        ) from exc

    return _normalize_audio_info(info, url)


async def extract_audio_media_info(url: str) -> dict[str, Any]:
    """Validate and analyze a URL without downloading media."""
    try:
        safe_url = validate_video_url(url)
    except Exception as exc:
        raise AudioMediaInfoError(
            f"Invalid media URL: {str(exc)[:300]}"
        ) from exc

    return await asyncio.to_thread(_extract_audio_info, safe_url)
