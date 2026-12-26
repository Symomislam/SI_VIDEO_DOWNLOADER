"""SI VIDEO DOWNLOADER - RGB Quantum Premium Progress Display."""

RGB_DOTS = (
    "🔴", "🟠", "🟡", "🟢", "🔵",
    "🟣", "🩷", "❤️", "💛", "💚",
    "🩵", "💙", "💜", "🤍", "🧡",
    "💗", "💖", "💎", "🌈", "✨",
)
DIM_DOT = "⚪"
SEGMENT_COUNT = 20


def _number(value):
    try:
        number = float(value)
        return number if number >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def format_bytes(value):
    number = _number(value)
    if number is None:
        return "Unknown"
    units = ("B", "KB", "MB", "GB", "TB")
    index = 0
    while number >= 1024 and index < 4:
        number /= 1024
        index += 1
    return f"{int(number)} {units[index]}" if index == 0 else f"{number:.2f} {units[index]}"


def format_speed(value):
    number = _number(value)
    return "Calculating..." if number is None else format_bytes(number) + "/s"


def format_eta(value):
    number = _number(value)
    if number is None:
        return "Calculating..."
    seconds = int(number)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"


def calculate_progress(data):
    downloaded = _number(data.get("downloaded_bytes")) or 0
    total = _number(data.get("total_bytes"))

    if str(data.get("status", "")).lower() == "completed":
        return {
            "known": True, "percentage": 100.0, "active_dots": 20,
            "downloaded_bytes": int(downloaded),
            "total_bytes": int(total) if total and total > 0 else None,
        }

    if total is None or total <= 0:
        return {
            "known": False, "percentage": None, "active_dots": 0,
            "downloaded_bytes": int(downloaded), "total_bytes": None,
        }

    percentage = max(0.0, min(100.0, downloaded * 100 / total))
    return {
        "known": True,
        "percentage": percentage,
        "active_dots": min(20, int(percentage / 5)),
        "downloaded_bytes": int(downloaded),
        "total_bytes": int(total),
    }


def render_progress_dots(data, frame=0):
    result = calculate_progress(data)
    active = result["active_dots"]
    frame = int(frame) % SEGMENT_COUNT
    rows = []

    for row in range(2):
        items = []
        for column in range(10):
            position = row * 10 + column
            if position < active:
                color_index = (column + row * 5 + frame) % SEGMENT_COUNT
                items.append(RGB_DOTS[color_index])
            else:
                items.append(DIM_DOT)
        rows.append(" ".join(items))

    return "\n".join(rows)


def _stat_card(icon, heading, value, subtitle):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━╮\n"
        "┃ " + icon + " <b>" + heading + "</b>\n"
        "┃ <b>" + value + "</b>\n"
        "┃ <i>" + subtitle + "</i>\n"
        "╰━━━━━━━━━━━━━━━━━━━━╯"
    )


def render_progress_message(data, frame=0):
    result = calculate_progress(data)
    status = str(data.get("status") or "running").upper()

    percentage = (
        f'{result["percentage"]:.1f}%'
        if result["known"] else "Calculating..."
    )
    total = (
        format_bytes(result["total_bytes"])
        if result["total_bytes"] is not None else "Calculating..."
    )
    eta = "00:00" if status == "COMPLETED" else format_eta(data.get("eta"))

    if status == "COMPLETED":
        status_icon = "✅"
    elif status in ("FAILED", "ERROR"):
        status_icon = "❌"
    elif status == "CANCELLED":
        status_icon = "⛔"
    else:
        status_icon = "⚡"

    cards = [
        _stat_card("📥", "𝗗𝗢𝗪𝗡𝗟𝗢𝗔𝗗𝗘𝗗 𝗗𝗔𝗧𝗔",
                   format_bytes(result["downloaded_bytes"]), "Received Data"),
        _stat_card("⚡", "𝗧𝗥𝗔𝗡𝗦𝗙𝗘𝗥 𝗦𝗣𝗘𝗘𝗗",
                   format_speed(data.get("speed")), "Live Transfer Rate"),
        _stat_card("📦", "𝗧𝗢𝗧𝗔𝗟 𝗙𝗜𝗟𝗘 𝗦𝗜𝗭𝗘",
                   total, "Complete File Size"),
        _stat_card("⏳", "𝗧𝗜𝗠𝗘 𝗥𝗘𝗠𝗔𝗜𝗡𝗜𝗡𝗚",
                   eta, "Estimated Remaining Time"),
    ]

    lines = [
        "✦ <b>SI VIDEO DOWNLOADER</b> ✦",
        "<b>⚡ SI RGB QUANTUM ENGINE ⚡</b>",
        "",
        status_icon + " <b>STATUS: " + status + "</b>",
        "💠 <b>DOWNLOAD PROGRESS: " + percentage + "</b>",
        "",
        render_progress_dots(data, frame),
        "",
        "✦ <b>PREMIUM DOWNLOAD STATISTICS</b> ✦",
        "",
    ]
    lines.extend(cards)

    if status == "COMPLETED":
        lines.extend(["", "🎉 <b>DOWNLOAD SUCCESSFULLY COMPLETED!</b>"])
    elif status in ("FAILED", "ERROR"):
        lines.extend(["", "⚠️ <b>DOWNLOAD FAILED</b>"])
    elif status == "CANCELLED":
        lines.extend(["", "⛔ <b>DOWNLOAD CANCELLED</b>"])

    lines.extend(["", "━━━━━━━━━━━━━━━━━━━━", "💎 <b>POWERED BY SI TEAM</b> 💎"])
    return "\n".join(lines)
