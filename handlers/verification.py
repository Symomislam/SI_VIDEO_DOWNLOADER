from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from services.verification.channel_service import (
    check_user_membership, is_owner, list_active_channels,
    add_required_channel, remove_required_channel
)
from handlers.main_menu import send_main_menu
from keyboards.verification import (
    verification_keyboard, premium_verification_message,
    premium_success_message
)

router = Router(name="channel_verification")

async def show_membership_status(message, bot, user_id):
    if is_owner(user_id):
        await message.answer(
            "👑 <b>OWNER ACCESS ACTIVATED</b>",
            parse_mode="HTML"
        )
        await send_main_menu(message)
        return

    result = await check_user_membership(bot, user_id)

    if result["ok"]:
        from handlers.password_access import continue_after_verification
        await message.answer(
            "✅ <b>CHANNEL MEMBERSHIP VERIFIED</b>",
            parse_mode="HTML"
        )
        await continue_after_verification(message, user_id)
        return

    channels = list(result["missing"])
    known = {c["id"] for c in channels}

    for item in result["errors"]:
        channel = item["channel"]
        if channel["id"] not in known:
            channels.append(channel)

    text = premium_verification_message()

    if result["errors"]:
        text += (
            "\n\n⚠️ <b>Some channels could not be checked.</b>\n"
            "বটের Channel Admin Access পরীক্ষা করুন।"
        )

    await message.answer(
        text,
        reply_markup=verification_keyboard(channels),
        parse_mode="HTML"
    )

@router.message(Command("verify"))
async def verify_command(message: Message, bot):
    if message.from_user:
        await show_membership_status(message, bot, message.from_user.id)

@router.callback_query(F.data == "verify_channels")
async def verify_callback(callback: CallbackQuery, bot):
    if not callback.from_user:
        await callback.answer()
        return

    if is_owner(callback.from_user.id):
        await callback.answer("👑 Owner access is already active.")
        return

    result = await check_user_membership(bot, callback.from_user.id)

    if result["ok"]:
        await callback.answer("🎉 Verification Successful!", show_alert=True)
        if callback.message:
            from handlers.password_access import continue_after_verification
            await callback.message.answer(
                "✅ <b>CHANNEL MEMBERSHIP VERIFIED</b>",
                parse_mode="HTML"
            )
            await continue_after_verification(
                callback.message, callback.from_user.id
            )
        return

    await callback.answer(
        "⚠️ কিছু Required Channel-এ Join বাকি আছে।",
        show_alert=True
    )

    if callback.message:
        await show_membership_status(
            callback.message, bot, callback.from_user.id
        )

@router.message(Command("channels"))
async def owner_channels(message: Message):
    if not message.from_user or not is_owner(message.from_user.id):
        return

    channels = await list_active_channels()
    if not channels:
        await message.answer("📭 কোনো Active Required Channel নেই।")
        return

    lines = [
        f"🔹 <b>{c['channel_name']}</b>\n{c['channel_link']}"
        for c in channels
    ]
    await message.answer(
        "📢 <b>ACTIVE REQUIRED CHANNELS</b>\n\n" +
        "\n\n".join(lines),
        parse_mode="HTML"
    )

@router.message(Command("addchannel"))
async def owner_add_channel(message: Message):
    if not message.from_user or not is_owner(message.from_user.id):
        return

    raw = (message.text or "").partition(" ")[2]
    parts = [p.strip() for p in raw.split("|", 1)]

    if len(parts) != 2:
        await message.answer(
            "➕ ব্যবহার:\n/addchannel Channel Name | https://t.me/channelname"
        )
        return

    try:
        row_id = await add_required_channel(parts[0], parts[1])
        await message.answer(f"✅ Channel added successfully. ID: {row_id}")
    except Exception as exc:
        await message.answer(f"❌ Channel add failed: {exc}")

@router.message(Command("removechannel"))
async def owner_remove_channel(message: Message):
    if not message.from_user or not is_owner(message.from_user.id):
        return

    raw = (message.text or "").partition(" ")[2].strip()
    if not raw.isdigit():
        await message.answer("ব্যবহার: /removechannel ID")
        return

    removed = await remove_required_channel(int(raw))
    await message.answer(
        "✅ Channel deactivated successfully."
        if removed else "❌ Active channel not found."
    )
