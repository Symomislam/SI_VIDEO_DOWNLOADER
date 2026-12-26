"""SI VIDEO DOWNLOADER - independent Audio Download Handler."""

import re

from aiogram import Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from handlers.main_menu import check_menu_access
from services.downloader.link_validator import (
    validate_video_url,
    LinkValidationError,
)
from services.downloader.platform_detector import detect_platform
from services.downloader.audio_media_info import (
    extract_audio_media_info,
    AudioMediaInfoError,
)
from services.downloader.audio_format_selector import build_audio_options
from services.downloader.audio_job_manager import create_audio_job
from config.settings import get_settings

router = Router(name="si_audio_download")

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

OUTPUT_FORMATS = ("mp3", "m4a", "opus", "wav", "flac")


def _user_key(message_or_callback):
    callback_message = getattr(message_or_callback, "message", None)

    if callback_message is not None:
        chat_id = callback_message.chat.id
    else:
        chat_id = message_or_callback.chat.id

    return (
        chat_id,
        message_or_callback.from_user.id,
    )


def _platform_keyboard():
    rows = []
    for start in range(0, len(PLATFORM_BUTTONS), 3):
        rows.append([
            InlineKeyboardButton(
                text=label,
                callback_data="sia:" + key,
            )
            for label, key in PLATFORM_BUTTONS[start:start + 3]
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _audio_options_keyboard(options):
    rows = []
    row = []

    for index, item in enumerate(options):
        label = item.get("label", "Audio format")
        size = item.get("filesize")

        if size:
            from services.downloader.progress_display import format_bytes
            label += " • " + format_bytes(size)

        button_text = "🎵 " + label
        row.append(
            InlineKeyboardButton(
                text=button_text[:60],
                callback_data=f"saf:{index}",
            )
        )

        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _output_keyboard():
    rows = []
    row = []

    for output in OUTPUT_FORMATS:
        row.append(
            InlineKeyboardButton(
                text="💠 " + output.upper(),
                callback_data="sao:" + output,
            )
        )
        if len(row) == 3:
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


def _platform_matches(selected, detected):
    if selected == "other":
        return detected == "other"
    return selected == detected


@router.callback_query(F.data == "menu:audio")
async def open_audio_platforms(callback: CallbackQuery, bot):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    if not await check_menu_access(
        callback.from_user.id, bot, callback
    ):
        return

    key = _user_key(callback)
    _SELECTED.pop(key, None)
    _PENDING.pop(key, None)

    await callback.answer("Audio Download")

    await callback.message.answer(
        "💎 <b>SI AUDIO DOWNLOADER</b> 💎\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎵 <b>SELECT YOUR AUDIO PLATFORM</b>\n\n"
        "🔎 Smart Link Validation\n"
        "🎧 Source Audio Analysis\n"
        "💠 Available Bitrate Selection\n"
        "⚡ Premium Audio Download Engine\n"
        "📦 Telegram Audio Delivery\n\n"
        "👇 <b>CHOOSE YOUR PLATFORM</b>\n\n"
        "👑 <b>POWERED BY SI TEAM</b>",
        reply_markup=_platform_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("sia:"))
async def select_audio_platform(callback: CallbackQuery):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    selected = callback.data.partition(":")[2]
    valid = {key for _, key in PLATFORM_BUTTONS}

    if selected not in valid:
        await callback.answer("Invalid platform.", show_alert=True)
        return

    key = _user_key(callback)
    _SELECTED[key] = selected
    _PENDING.pop(key, None)

    label = next(
        label for label, platform in PLATFORM_BUTTONS
        if platform == selected
    )

    await callback.answer("Platform selected")
    await callback.message.answer(
        "💎 <b>SI AUDIO DOWNLOADER</b>\n\n"
        "✅ PLATFORM SELECTED: " + label + "\n\n"
        "🔗 এখন এই Platform-এর Audio URL পাঠাও।",
        parse_mode="HTML",
    )


@router.message(
    lambda message: bool(
        message.from_user
        and message.text
        and ("http://" in message.text.lower()
             or "https://" in message.text.lower())
        and (message.chat.id, message.from_user.id) in _SELECTED
    )
)
async def receive_audio_url(message: Message):
    if not message.from_user or not message.text:
        return

    key = _user_key(message)
    selected_platform = _SELECTED.get(key)

    if not selected_platform:
        return

    url = _extract_url(message.text)
    if not url:
        await message.answer("⚠️ একটি সঠিক Audio URL পাঠাও।")
        return

    try:
        safe_url = validate_video_url(url)
    except LinkValidationError as exc:
        await message.answer("❌ Link rejected: " + str(exc))
        return
    except Exception as exc:
        await message.answer("❌ URL validation failed: " + str(exc)[:300])
        return

    detected = detect_platform(safe_url)
    detected_key = (
        detected.get("key", "other")
        if isinstance(detected, dict)
        else str(detected or "other")
    )
    detected_name = (
        detected.get("name", detected_key.title())
        if isinstance(detected, dict)
        else detected_key.title()
    )

    if not _platform_matches(selected_platform, detected_key):
        expected = next(
            label for label, platform in PLATFORM_BUTTONS
            if platform == selected_platform
        )
        await message.answer(
            "⚠️ <b>PLATFORM MISMATCH</b>\n\n"
            "Selected: " + expected + "\n"
            "Detected: " + detected_name + "\n\n"
            "সঠিক Platform-এর URL পাঠাও অথবা আবার Platform নির্বাচন করো।",
            reply_markup=_platform_keyboard(),
            parse_mode="HTML",
        )
        return

    status = await message.answer(
        "💎 <b>SI AUDIO DOWNLOADER</b>\n\n"
        "✅ PLATFORM VERIFIED: " + detected_name + "\n"
        "🔎 LINK VALIDATION: PASSED\n"
        "⏳ AUDIO ANALYSIS: PROCESSING...",
        parse_mode="HTML",
    )

    try:
        media = await extract_audio_media_info(safe_url)
        options = build_audio_options(media)

        if not options:
            await status.edit_text(
                "⚠️ এই URL-এ কোনো selectable Audio format পাওয়া যায়নি।"
            )
            return

        _PENDING[key] = {
            "url": safe_url,
            "platform": detected_key,
            "media": media,
            "options": options,
        }

        duration = media.get("duration")
        duration_text = (
            f"{int(duration) // 60:02d}:{int(duration) % 60:02d}"
            if isinstance(duration, (int, float)) and duration >= 0
            else "Unknown"
        )

        await status.edit_text(
            "💎 <b>SI AUDIO DOWNLOADER</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "✅ PLATFORM VERIFIED: " + detected_name + "\n"
            "🎵 TITLE: " + str(media.get("title") or "Untitled")[:180] + "\n"
            "⏱ DURATION: " + duration_text + "\n"
            "🎧 AVAILABLE AUDIO FORMATS: " + str(len(options)) + "\n\n"
            "👇 <b>SELECT AUDIO BITRATE / SOURCE FORMAT</b>\n"
            "<i>Only source-provided formats are displayed.</i>",
            reply_markup=_audio_options_keyboard(options),
            parse_mode="HTML",
        )

    except (AudioMediaInfoError, Exception) as exc:
        await status.edit_text(
            "⚠️ <b>AUDIO ANALYSIS FAILED</b>\n\n"
            + str(exc)[:600],
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("saf:"))
async def select_audio_quality(callback: CallbackQuery):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    key = _user_key(callback)
    pending = _PENDING.get(key)

    if not pending:
        await callback.answer(
            "Selection expired. Send the URL again.",
            show_alert=True,
        )
        return

    try:
        index = int(callback.data.partition(":")[2])
        option = pending["options"][index]
    except (ValueError, IndexError, TypeError):
        await callback.answer("Invalid audio selection.", show_alert=True)
        return

    pending["selected_format_id"] = option["format_id"]
    pending["selected_label"] = option["label"]

    await callback.answer("Audio quality selected")
    await callback.message.answer(
        "🎵 <b>AUDIO SOURCE SELECTED</b>\n"
        "💠 " + str(option["label"]) + "\n\n"
        "👇 <b>NOW SELECT OUTPUT FORMAT</b>",
        reply_markup=_output_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("sao:"))
async def select_audio_output(
    callback: CallbackQuery,
    si_audio_coordinator,
    si_audio_worker_pool,
):
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    key = _user_key(callback)
    pending = _PENDING.get(key)

    if not pending or not pending.get("selected_format_id"):
        await callback.answer(
            "Select an audio source format first.",
            show_alert=True,
        )
        return

    output_format = callback.data.partition(":")[2].lower()
    if output_format not in OUTPUT_FORMATS:
        await callback.answer("Invalid output format.", show_alert=True)
        return

    await callback.answer("Preparing Audio Job")

    settings = get_settings()

    try:
        created = await create_audio_job(
            user_id=callback.from_user.id,
            platform=pending["platform"],
            source_url=pending["url"],
            quality=pending["selected_format_id"],
            output_format=output_format,
            db_path=settings.database_path,
        )

        if created.get("duplicate"):
            await callback.message.answer(
                "⚠️ এই URL-এর একটি Audio Job ইতিমধ্যে active আছে।\n"
                "🆔 JOB ID: " + str(created["job_id"]) + "\n"
                "STATUS: " + str(created["status"]).upper()
            )
            return

        job_id = created["job_id"]
        progress_message = await callback.message.answer(
            "💎 <b>SI AUDIO DOWNLOADER</b>\n"
            "⚡ PREMIUM AUDIO ENGINE\n\n"
            "STATUS: QUEUED\n"
            "PROGRESS: Preparing...\n"
            "⚫" * 20 + "\n\n"
            "🎧 SOURCE: " + str(pending["selected_label"]) + "\n"
            "📦 OUTPUT: " + output_format.upper() + "\n"
            "🌐 PLATFORM: " + pending["platform"].upper() + "\n"
            "🆔 JOB ID: " + str(job_id) + "\n\n"
            "👑 POWERED BY SI TEAM",
            parse_mode="HTML",
        )

        si_audio_coordinator.attach(
            job_id,
            callback.bot,
            callback.message.chat.id,
            progress_message.message_id,
        )

        si_audio_worker_pool.notify_new_job()
        _PENDING.pop(key, None)

    except Exception as exc:
        await callback.message.answer(
            "❌ Could not create Audio Job:\n" + str(exc)[:500]
        )
