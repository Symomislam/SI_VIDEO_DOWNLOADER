"""Real available quality and format selection for SI VIDEO DOWNLOADER."""

def _size(value):
    try:
        number = int(value)
        return number if number > 0 else 0
    except (TypeError, ValueError):
        return 0


def _height(value):
    try:
        number = int(value)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def build_quality_options(media_info):
    """
    Build options exclusively from formats actually returned by yt-dlp.
    No artificial resolutions or formats are generated.
    """
    raw_formats = media_info.get("formats") or []
    grouped = {}

    for item in raw_formats:
        if not isinstance(item, dict):
            continue

        height = _height(item.get("height"))
        format_id = str(item.get("format_id") or "").strip()
        ext = str(item.get("ext") or "").lower().strip()

        if height is None or not format_id:
            continue

        has_audio = bool(item.get("has_audio"))
        size = _size(item.get("filesize"))

        candidate = {
            "height": height,
            "format_id": format_id,
            "ext": ext,
            "has_audio": has_audio,
            "filesize": size or None,
        }

        # Prefer MP4, then formats containing audio, then known file size.
        score = (
            ext == "mp4",
            has_audio,
            size > 0,
            size,
        )

        current = grouped.get(height)
        if current is None or score > current["_score"]:
            candidate["_score"] = score
            grouped[height] = candidate

    options = []

    for height in sorted(grouped):
        item = dict(grouped[height])
        item.pop("_score", None)

        item["label"] = f"{height}p"
        item["format"] = item["ext"] or "unknown"

        if item["has_audio"]:
            item["format_selector"] = item["format_id"]
        else:
            item["format_selector"] = (
                item["format_id"] + "+bestaudio"
            )

        options.append(item)

    return options


def get_quality_labels(media_info):
    """Return only actual available resolution labels."""
    return [item["label"] for item in build_quality_options(media_info)]


def get_quality_option(media_info, height):
    """Find one real available quality; return None if unavailable."""
    try:
        requested = int(height)
    except (TypeError, ValueError):
        return None

    for item in build_quality_options(media_info):
        if item["height"] == requested:
            return item

    return None


def get_format_summary(media_info):
    """Summarize actual video extensions found in source formats."""
    extensions = set()

    for item in media_info.get("formats") or []:
        if not isinstance(item, dict):
            continue
        if item.get("ext") and item.get("height"):
            extensions.add(str(item["ext"]).lower())

    return sorted(extensions)
