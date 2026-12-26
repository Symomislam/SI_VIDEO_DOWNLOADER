"""Premium progress display for SI Audio Downloader."""

from services.downloader.progress_display import (
    RGB_DOTS, DIM_DOT, SEGMENT_COUNT,
    calculate_progress, render_progress_dots,
    format_bytes, format_speed, format_eta, _stat_card,
)


def render_audio_progress_message(data, frame=0):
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
    elif status in ("CANCELLED", "CANCEL_REQUESTED"):
        status_icon = "⛔"
    else:
        status_icon = "⚡"

    cards = [
        _stat_card("🎵", "𝗗𝗢𝗪𝗡𝗟𝗢𝗔𝗗𝗘𝗗 𝗔𝗨𝗗𝗜𝗢",
                   format_bytes(result["downloaded_bytes"]), "Received Audio Data"),
        _stat_card("⚡", "𝗧𝗥𝗔𝗡𝗦𝗙𝗘𝗥 𝗦𝗣𝗘𝗘𝗗",
                   format_speed(data.get("speed")), "Live Audio Transfer Rate"),
        _stat_card("📦", "𝗧𝗢𝗧𝗔𝗟 𝗔𝗨𝗗𝗜𝗢 𝗦𝗜𝗭𝗘",
                   total, "Complete Audio File Size"),
        _stat_card("⏳", "𝗧𝗜𝗠𝗘 𝗥𝗘𝗠𝗔𝗜𝗡𝗜𝗡𝗚",
                   eta, "Estimated Remaining Time"),
    ]

    lines = [
        "✦ <b>SI AUDIO DOWNLOADER</b> ✦",
        "<b>⚡ SI RGB QUANTUM ENGINE ⚡</b>",
        "",
        status_icon + " <b>STATUS: " + status + "</b>",
        "💠 <b>DOWNLOAD PROGRESS: " + percentage + "</b>",
        "",
        render_progress_dots(data, frame),
        "",
        "✦ <b>PREMIUM AUDIO STATISTICS</b> ✦",
        "",
    ]
    lines.extend(cards)

    if status == "COMPLETED":
        lines.extend(["", "🎉 <b>AUDIO DOWNLOAD SUCCESSFULLY COMPLETED!</b>"])
    elif status in ("FAILED", "ERROR"):
        lines.extend(["", "⚠️ <b>AUDIO DOWNLOAD FAILED</b>"])
    elif status in ("CANCELLED", "CANCEL_REQUESTED"):
        lines.extend(["", "⛔ <b>AUDIO DOWNLOAD CANCELLED</b>"])

    lines.extend(["", "━━━━━━━━━━━━━━━━━━━━", "💎 <b>POWERED BY SI TEAM</b> 💎"])
    return "\n".join(lines)
