"""SI VIDEO DOWNLOADER - 15-platform selection and download handlers."""

import re

from aiogram import Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from services.downloader.link_validator import (
    validate_video_url,
    LinkValidationError,
)
from services.downloader.platform_detector import detect_platform
from services.downloader.media_info import extract_media_info
from services.downloader.format_selector import build_quality_options
from services.downloader.download_manager import (
    create_download_job,
    queue_position,
)
from config.settings import get_settings
from handlers.main_menu import check_menu_access

router = Router(name="si_download")

_SELECTED = {}
_PENDING = {}

PLATFORM_BUTTONS = (
    ("▶️ YouTube", "youtube"),
    ("📘 Facebook", "facebook"),
    ("📸 Instagram", "instagram"),
    ("🎵 TikTok", "tiktok"),
    ("✈️ Telegram", "telegram"),
    ("𝕏 X / Twitter", "x"),
    ("👻 Snapchat", "snapchat"),
    ("📌 Pinterest", "pinterest"),
    ("🎬 Vimeo", "vimeo"),
    ("▶️ Dailymotion", "dailymotion"),
    ("🟣 Twitch", "twitch"),
    ("👽 Reddit", "reddit"),
    ("🧵 Threads", "threads"),
    ("💚 Likee", "likee"),
    ("🌐 Other Sites", "other"),
)


def platform_selection_keyboard():
    """Exactly 15 platform buttons arranged in 3 columns and 5 rows."""
    rows = []

    for start in range(0, len(PLATFORM_BUTTONS), 3):
        row = [
            InlineKeyboardButton(
                text=label,
                callback_data="sip:" + key,
            )
            for label, key in PLATFORM_BUTTONS[start:start + 3]
        ]
        rows.append(row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _quality_keyboard(options):
    rows = []
    row = []

    for item in options:
        label = item["label"]
        size = item.get("filesize")
        suffix = ""

        if size:
            from services.downloader.progress_display import format_bytes
            suffix = " • " + format_bytes(size)

        row.append(
            InlineKeyboardButton(
                text="💠 " + label + suffix,
                callback_data="siq:" + str(item["height"]),
            )
        )

        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _extract_url(text):
    match = re.search(
        r"https?://[^\s<>]+",
        text or "",
        re.IGNORECASE,
    )
    if not match:
        return None

    return match.group(0).rstrip(".,!?)]}>'\"")


def _platform_matches(selected_key, detected_key):
    if selected_key == "other":
        return detected_key == "other"
    return selected_key == detected_key


@router.callback_query(F.data == "menu:video")
async def open_platform_selection(callback: CallbackQuery, bot):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    if not await check_menu_access(
        callback.from_user.id, bot, callback
    ):
        return

    await callback.answer("Select your video platform")

    key = (callback.message.chat.id, callback.from_user.id)
    _SELECTED.pop(key, None)
    _PENDING.pop(key, None)

    await callback.message.answer(
        "✦ SI VIDEO DOWNLOADER ✦\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🌐 <b>SELECT YOUR VIDEO PLATFORM</b>\n\n"
        "Choose where your video is hosted.\n"
        "Then send the video link from that platform.\n\n"
        "💠 15 PLATFORM SYSTEMS\n"
        "⚡ Smart Platform Verification\n"
        "🎞 Source-based Quality Selection\n\n"
        "✦ SI TEAM ✦",
        reply_markup=platform_selection_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("sip:"))
async def select_platform(callback: CallbackQuery):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    selected_key = callback.data.partition(":")[2]
    valid_keys = {key for _, key in PLATFORM_BUTTONS}

    if selected_key not in valid_keys:
        await callback.answer(
            "Invalid platform selection.",
            show_alert=True,
        )
        return

    key = (callback.message.chat.id, callback.from_user.id)
    _SELECTED[key] = selected_key
    _PENDING.pop(key, None)

    label = next(
        label for label, item_key in PLATFORM_BUTTONS
        if item_key == selected_key
    )

    await callback.answer("Platform selected")

    await callback.message.answer(
        "✦ SI VIDEO DOWNLOADER ✦\n\n"
        "✅ PLATFORM SELECTED: " + label + "\n\n"
        "🔗 Now send your video URL from this platform.\n"
        "The link will be checked before media analysis.\n\n"
        "✦ SI TEAM ✦"
    )


@router.message(
    lambda message: bool(
        message.text
        and (
            "http://" in message.text.lower()
            or "https://" in message.text.lower()
        )
    )
)
async def receive_video_url(message: Message):
    if not message.from_user or not message.text:
        return

    key = (message.chat.id, message.from_user.id)
    selected_key = _SELECTED.get(key)

    if not selected_key:
        await message.answer(
            "🌐 Please select a platform first:",
            reply_markup=platform_selection_keyboard(),
        )
        return

    url = _extract_url(message.text)

    if not url:
        await message.answer("⚠️ Please send a valid video URL.")
        return

    try:
        safe_url = validate_video_url(url)
    except LinkValidationError as exc:
        await message.answer("❌ Link rejected: " + str(exc))
        return

    platform = detect_platform(safe_url)

    if not _platform_matches(selected_key, platform["key"]):
        expected = next(
            label for label, item_key in PLATFORM_BUTTONS
            if item_key == selected_key
        )

        await message.answer(
            "⚠️ PLATFORM MISMATCH\n\n"
            "Selected platform: " + expected + "\n"
            "Detected platform: " + platform["name"] + "\n\n"
            "Please send a matching link or select another platform.",
            reply_markup=platform_selection_keyboard(),
        )
        return

    status_message = await message.answer(
        "✦ SI VIDEO DOWNLOADER ✦\n\n"
        "✅ PLATFORM VERIFIED: " + platform["name"] + "\n"
        "🔎 LINK VALIDATION: PASSED\n"
        "⏳ MEDIA ANALYSIS: PROCESSING...\n\n"
        "Checking available video qualities..."
    )

    try:
        media = await extract_media_info(safe_url)
        options = build_quality_options(media)

        if not options:
            await status_message.edit_text(
                "⚠️ No selectable video quality was found for this link."
            )
            return

        _PENDING[key] = {
            "url": safe_url,
            "platform": platform["key"],
            "media": media,
            "options": options,
        }

        title = str(media.get("title") or "Untitled")[:180]
        duration = media.get("duration")

        duration_text = (
            f"{int(duration) // 60:02d}:{int(duration) % 60:02d}"
            if isinstance(duration, (int, float)) and duration >= 0
            else "Unknown"
        )

        await status_message.edit_text(
            "✦ SI VIDEO DOWNLOADER ✦\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "✅ PLATFORM VERIFIED\n"
            "🌐 PLATFORM: " + platform["name"] + "\n"
            "🎬 TITLE: " + title + "\n"
            "⏱ DURATION: " + duration_text + "\n\n"
            "💠 SELECT AN AVAILABLE VIDEO QUALITY:\n"
            "Only source-provided resolutions are shown.\n\n"
            "✦ SI TEAM ✦",
            reply_markup=_quality_keyboard(options),
        )

    except Exception as exc:
        await status_message.edit_text(
            "⚠️ MEDIA ANALYSIS FAILED\n\n"
            + str(exc)[:700]
            + "\n\nPlease check the link and try again."
        )


@router.callback_query(F.data.startswith("siq:"))
async def select_video_quality(
    callback: CallbackQuery,
    si_download_coordinator,
    si_download_worker_pool,
):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    key = (callback.message.chat.id, callback.from_user.id)
    pending = _PENDING.get(key)

    if not pending:
        await callback.answer(
            "This quality selection expired. Please send the link again.",
            show_alert=True,
        )
        return

    try:
        height = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer(
            "Invalid quality selection.",
            show_alert=True,
        )
        return

    option = next(
        (
            item for item in pending["options"]
            if int(item["height"]) == height
        ),
        None,
    )

    if option is None:
        await callback.answer(
            "This quality is not available.",
            show_alert=True,
        )
        return

    await callback.answer("Quality selected: " + option["label"])

    settings = get_settings()
    user_id = callback.from_user.id

    try:
        created = await create_download_job(
            user_id=user_id,
            platform=pending["platform"],
            source_url=pending["url"],
            quality=option["label"],
            db_path=settings.database_path,
        )

        if created["duplicate"]:
            await callback.message.answer(
                "⚠️ This link already has an active download.\n"
                "Job ID: " + str(created["job_id"]) + "\n"
                "Status: " + str(created["status"]).upper()
            )
            return

        job_id = created["job_id"]

        progress_message = await callback.message.answer(
            "✦ SI VIDEO DOWNLOADER ✦\n"
            "PREMIUM DOWNLOAD ENGINE\n\n"
            "STATUS: QUEUED\n"
            "PROGRESS: Calculating...\n"
            + "⚫" * 20 + "\n\n"
            "🎬 QUALITY: " + option["label"] + "\n"
            "🌐 PLATFORM: " + pending["platform"].upper() + "\n"
            "🆔 JOB ID: " + str(job_id) + "\n"
            "⏳ Preparing download worker...\n\n"
            "✦ SI TEAM ✦"
        )

        si_download_coordinator.attach(
            job_id,
            callback.bot,
            callback.message.chat.id,
            progress_message.message_id,
        )

        position = await queue_position(
            job_id, settings.database_path
        )

        await progress_message.edit_text(
            "✦ SI VIDEO DOWNLOADER ✦\n"
            "PREMIUM DOWNLOAD ENGINE\n\n"
            "STATUS: QUEUED\n"
            "PROGRESS: Calculating...\n"
            + "⚫" * 20 + "\n\n"
            "🎬 QUALITY: " + option["label"] + "\n"
            "🌐 PLATFORM: " + pending["platform"].upper() + "\n"
            "🆔 JOB ID: " + str(job_id) + "\n"
            "📍 QUEUE POSITION: " + str(position or 1) + "\n\n"
            "✦ SI TEAM ✦"
        )

        si_download_worker_pool.notify_new_job()
        _PENDING.pop(key, None)

    except Exception as exc:
        await callback.message.answer(
            "❌ Could not create the download job:\n"
            + str(exc)[:600]
        )
