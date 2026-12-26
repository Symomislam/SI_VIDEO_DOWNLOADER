"""SI VIDEO DOWNLOADER - real audio format selection."""

def _positive_number(value):
    try:
        number = float(value)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def _positive_size(value):
    number = _positive_number(value)
    return int(number) if number is not None else None


def build_audio_options(media_info):
    """
    Return only audio formats reported by the source.
    Prefer audio-only formats and higher available audio bitrates.
    """
    raw_formats = media_info.get("formats") or []
    grouped = {}

    for item in raw_formats:
        if not isinstance(item, dict):
            continue

        format_id = str(item.get("format_id") or "").strip()
        if not format_id:
            continue

        codec = str(item.get("acodec") or "").strip()
        has_audio = item.get("has_audio")

        if codec.lower() in ("", "none") and not has_audio:
            continue

        ext = str(item.get("ext") or "").strip().lower()
        bitrate = (
            _positive_number(item.get("abr"))
            or _positive_number(item.get("tbr"))
        )
        size = (
            _positive_size(item.get("filesize"))
            or _positive_size(item.get("filesize_approx"))
        )

        has_video = (
            str(item.get("vcodec") or "").strip().lower()
            not in ("", "none")
        )

        candidate = {
            "format_id": format_id,
            "ext": ext or "unknown",
            "abr": round(bitrate) if bitrate else None,
            "filesize": size,
            "audio_codec": codec or "unknown",
            "has_video": has_video,
            "format_selector": format_id,
        }

        score = (
            not has_video,
            bitrate or 0,
            size or 0,
        )

        current = grouped.get(format_id)
        if current is None or score > current["_score"]:
            candidate["_score"] = score
            grouped[format_id] = candidate

    options = []

    for item in grouped.values():
        item = dict(item)
        item.pop("_score", None)

        bitrate_text = (
            f'{item["abr"]} kbps'
            if item["abr"] else "Bitrate unknown"
        )
        item["label"] = f'{bitrate_text} • {item["ext"].upper()}'
        options.append(item)

    options.sort(
        key=lambda item: (
            item["abr"] or 0,
            not item["has_video"],
            item["filesize"] or 0,
        ),
        reverse=True,
    )

    return options


def get_audio_option(media_info, format_id):
    """Return a matching real source format, or None."""
    requested = str(format_id or "").strip()
    if not requested:
        return None

    for item in build_audio_options(media_info):
        if item["format_id"] == requested:
            return item

    return None


def get_audio_format_summary(media_info):
    """Return actual audio extensions found in source formats."""
    extensions = set()

    for item in build_audio_options(media_info):
        if item["ext"] != "unknown":
            extensions.add(item["ext"])

    return sorted(extensions)
