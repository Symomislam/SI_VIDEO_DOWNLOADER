from aiogram import Router, Bot
from aiogram.filters import Command
from aiogram.types import Message

from services.user_service import register_user
from services.verification.channel_service import (
    check_user_membership, is_owner
)
from keyboards.verification import (
    verification_keyboard,
    premium_welcome,
    premium_verification_message
)
from handlers.main_menu import send_main_menu

router = Router(name="start_handler")


@router.message(Command("start"))
async def start_command(message: Message, bot: Bot):
    user = message.from_user
    if user is None:
        return

    await register_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name
    )

    if is_owner(user.id):
        await message.answer(
            premium_welcome() +
            "\n\n👑 <b>OWNER ACCESS ACTIVATED</b>\n"
            "Membership Verification is not required for the owner.",
            parse_mode="HTML"
        )
        await send_main_menu(message)
        return

    result = await check_user_membership(bot, user.id)

    if not result["ok"]:
        channels = list(result["missing"])
        known = {c["id"] for c in channels}

        for item in result["errors"]:
            channel = item["channel"]
            if channel["id"] not in known:
                channels.append(channel)

        text = premium_welcome() + "\n\n" + premium_verification_message()

        if result["errors"]:
            text += (
                "\n\n⚠️ <b>Verification Service Unavailable</b>\n"
                "কিছু চ্যানেল যাচাই করা যাচ্ছে না। "
                "অনুগ্রহ করে পরে আবার চেষ্টা করো।"
            )

        await message.answer(
            text,
            reply_markup=verification_keyboard(channels),
            parse_mode="HTML"
        )
        return

    from handlers.password_access import continue_after_verification
    await message.answer(
        "✅ <b>CHANNEL MEMBERSHIP VERIFIED</b>\n"
        "এখন Access Password যাচাই করা হবে।",
        parse_mode="HTML"
    )
    await continue_after_verification(message, user.id)
