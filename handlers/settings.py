
from aiogram import Router, F
from aiogram.types import CallbackQuery

from services.settings_service import (
    get_user_settings,
    set_user_setting,
    reset_user_settings,
)
from services.verification.channel_service import (
    check_user_membership,
    is_owner,
)
from keyboards.settings import (
    CATEGORIES,
    settings_home_keyboard,
    setting_options_keyboard,
    reset_confirmation_keyboard,
    settings_category_keyboard,
)
from keyboards.verification import (
    verification_keyboard,
    premium_verification_message,
)

router = Router(name="si_personal_settings")


async def _allowed(callback, bot):
    user = callback.from_user
    if not user:
        await callback.answer()
        return False

    if is_owner(user.id):
        return True

    result = await check_user_membership(bot, user.id)
    if result["ok"]:
        return True

    channels = list(result["missing"])
    known = {item["id"] for item in channels}

    for item in result["errors"]:
        channel = item["channel"]
        if channel["id"] not in known:
            channels.append(channel)

    await callback.answer(
        "🔐 Required Channel Membership is needed.",
        show_alert=True,
    )

    if callback.message:
        text = premium_verification_message()
        if result["errors"]:
            text += (
                "\n\n⚠️ Some channels could not be checked. "
                "Please try again later."
            )
        await callback.message.answer(
            text,
            reply_markup=verification_keyboard(channels),
            parse_mode="HTML",
        )
    return False


async def _show_home(callback):
    if not callback.message:
        return
    await callback.message.answer(
        "💎 <b>SI PERSONAL SETTINGS</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "⚡ Every change is saved automatically.\n"
        "🔐 These preferences belong only to your account.\n\n"
        "👇 <b>SELECT A SETTINGS CATEGORY</b>",
        reply_markup=settings_home_keyboard(),
        parse_mode="HTML",
    )


async def _show_category(callback, category):
    if not callback.message:
        return
    if category not in CATEGORIES:
        await callback.answer("Invalid category.", show_alert=True)
        return

    current = await get_user_settings(callback.from_user.id)
    await callback.message.answer(
        "💎 <b>" + CATEGORIES[category].upper() + "</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Select an option below.\n"
        "✓ indicates the currently saved value.\n\n"
        "⚡ Auto Save is enabled.",
        reply_markup=setting_options_keyboard(category, current),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu:settings")
async def open_settings(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return
    await callback.answer("Personal Settings")
    await _show_home(callback)


@router.callback_query(F.data == "siset:home")
async def settings_home(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return
    await callback.answer()
    await _show_home(callback)


@router.callback_query(F.data.startswith("siset:category:"))
async def settings_category(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    category = callback.data.rsplit(":", 1)[-1]
    if category not in CATEGORIES:
        await callback.answer("Invalid category.", show_alert=True)
        return

    await callback.answer()
    await _show_category(callback, category)


@router.callback_query(F.data.startswith("siset:options:"))
async def settings_options(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    category = callback.data.rsplit(":", 1)[-1]
    if category not in CATEGORIES:
        await callback.answer("Invalid category.", show_alert=True)
        return

    await callback.answer()
    await _show_category(callback, category)


@router.callback_query(F.data.startswith("siset:set:"))
async def save_setting(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.answer("Invalid setting.", show_alert=True)
        return

    _, _, key, value = parts

    try:
        await set_user_setting(callback.from_user.id, key, value)
        current = await get_user_settings(callback.from_user.id)
    except ValueError:
        await callback.answer("Unsupported setting value.", show_alert=True)
        return
    except Exception:
        await callback.answer(
            "Could not save this setting. Try again.",
            show_alert=True,
        )
        return

    await callback.answer("✓ Automatically saved")

    if not callback.message:
        return

    category = next(
        (
            name for name in CATEGORIES
            if key in {
                "video_quality", "video_delivery"
            } and name == "video"
            or key == "audio_format" and name == "audio"
            or key in {
                "confirm_download", "show_media_info", "save_history"
            } and name == "download"
            or key in {
                "audio_delivery", "delivery_notifications"
            } and name == "delivery"
            or key == "show_menu_emojis" and name == "interface"
        ),
        None,
    )

    if key == "video_delivery":
        category = "video"

    if category:
        await callback.message.edit_reply_markup(
            reply_markup=setting_options_keyboard(category, current)
        )
    else:
        await callback.message.answer(
            "✓ <b>SETTING SAVED</b>\n\n"
            "Your personal preference has been updated.",
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("siset:info:"))
async def setting_information(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    key = callback.data.rsplit(":", 1)[-1]
    current = await get_user_settings(callback.from_user.id)

    if key not in current:
        await callback.answer("Unknown setting.", show_alert=True)
        return

    await callback.answer(
        f"{key.replace('_', ' ').title()}: {current[key]}",
        show_alert=True,
    )


@router.callback_query(F.data == "siset:reset:confirm")
async def confirm_reset(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "⚠️ <b>RESET PERSONAL SETTINGS?</b>\n\n"
            "Only your own preferences will return to their defaults.\n"
            "Other users' settings and download history will not be affected.",
            reply_markup=reset_confirmation_keyboard(),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "siset:reset:no")
async def cancel_reset(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return
    await callback.answer("Reset cancelled.")
    await _show_home(callback)


@router.callback_query(F.data == "siset:reset:yes")
async def execute_reset(callback: CallbackQuery, bot):
    if not await _allowed(callback, bot):
        return

    try:
        await reset_user_settings(callback.from_user.id)
    except Exception:
        await callback.answer(
            "Reset failed. Please try again.",
            show_alert=True,
        )
        return

    await callback.answer("Personal settings reset.")
    await _show_home(callback)
