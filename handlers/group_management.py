from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, ChatMemberUpdated

from config.settings import get_settings
from services.group_management_service import (
    get_welcome,
    update_welcome
)

router = Router(name="si_group_management")


async def is_group_admin(message: Message, bot) -> bool:
    if not message.from_user:
        return False

    if message.from_user.id == get_settings().owner_id:
        return True

    try:
        member = await bot.get_chat_member(
            message.chat.id,
            message.from_user.id
        )
        return member.status in ("creator", "administrator")
    except Exception:
        return False


async def valid_group(message: Message, bot) -> bool:
    if message.chat.type not in ("group", "supergroup"):
        await message.answer(
            "এই Command গ্রুপের ভিতরে ব্যবহার করতে হবে।"
        )
        return False

    if not await is_group_admin(message, bot):
        await message.answer(
            "⛔ শুধু Group Admin এই সেটিংস পরিবর্তন করতে পারবেন।"
        )
        return False

    return True


@router.message(Command("welcomeon"))
async def welcome_on(message: Message, bot):
    if not await valid_group(message, bot):
        return

    await update_welcome(
        message.chat.id,
        welcome_enabled=1
    )
    await message.answer("✅ Automatic Welcome System চালু হয়েছে।")


@router.message(Command("welcomeoff"))
async def welcome_off(message: Message, bot):
    if not await valid_group(message, bot):
        return

    await update_welcome(
        message.chat.id,
        welcome_enabled=0
    )
    await message.answer("🔕 Automatic Welcome System বন্ধ হয়েছে।")


@router.message(Command("setwelcome"))
async def set_welcome(message: Message, command: CommandObject, bot):
    if not await valid_group(message, bot):
        return

    welcome_text = (command.args or "").strip()

    if not welcome_text:
        await message.answer(
            "ব্যবহার:\n/setwelcome তোমাকে আমাদের গ্রুপে স্বাগতম!"
        )
        return

    if len(welcome_text) > 900:
        await message.answer("⚠️ Welcome Text সর্বোচ্চ ৯০০ অক্ষর হতে পারবে।")
        return

    await update_welcome(
        message.chat.id,
        welcome_text=welcome_text
    )
    await message.answer("✅ এই গ্রুপের Welcome Message আপডেট হয়েছে।")


@router.message(Command("setwelcomephoto"))
async def set_welcome_photo(message: Message, bot):
    if not await valid_group(message, bot):
        return

    target = message if message.photo else message.reply_to_message

    if not target or not target.photo:
        await message.answer(
            "প্রথমে একটি Photo পাঠাও, অথবা Photo-তে Reply করে লিখো:\n"
            "/setwelcomephoto"
        )
        return

    photo_id = target.photo[-1].file_id

    await update_welcome(
        message.chat.id,
        welcome_photo=photo_id,
        welcome_video=None
    )
    await message.answer("✅ এই গ্রুপের Welcome Photo সংরক্ষিত হয়েছে।")


@router.message(Command("setwelcomevideo"))
async def set_welcome_video(message: Message, bot):
    if not await valid_group(message, bot):
        return

    target = message if message.video else message.reply_to_message

    if not target or not target.video:
        await message.answer(
            "প্রথমে একটি Video পাঠাও, অথবা Video-তে Reply করে লিখো:\n"
            "/setwelcomevideo"
        )
        return

    video_id = target.video.file_id

    await update_welcome(
        message.chat.id,
        welcome_video=video_id,
        welcome_photo=None
    )
    await message.answer("✅ এই গ্রুপের Welcome Video সংরক্ষিত হয়েছে।")


@router.message(Command("welcomestatus"))
async def welcome_status(message: Message, bot):
    if not await valid_group(message, bot):
        return

    data = await get_welcome(message.chat.id)

    await message.answer(
        "⚙️ SI GROUP WELCOME STATUS\n\n"
        f"Welcome: {'ON ✅' if data['enabled'] else 'OFF 🔕'}\n"
        f"Photo: {'SET ✅' if data['photo'] else 'NOT SET'}\n"
        f"Video: {'SET ✅' if data['video'] else 'NOT SET'}\n"
        f"Message: {data['text']}"
    )


@router.message(Command("welcometest"))
async def welcome_test(message: Message, bot):
    if not await valid_group(message, bot):
        return

    data = await get_welcome(message.chat.id)
    name = message.from_user.first_name if message.from_user else "Member"
    text = data["text"].replace("{first_name}", name)

    if data["video"]:
        await message.answer_video(
            data["video"],
            caption=text
        )
    elif data["photo"]:
        await message.answer_photo(
            data["photo"],
            caption=text
        )
    else:
        await message.answer(text)


@router.chat_member()
async def welcome_new_members(event: ChatMemberUpdated, bot):
    chat = event.chat

    if chat.type not in ("group", "supergroup"):
        return

    old = event.old_chat_member
    new = event.new_chat_member

    old_status = old.status
    new_status = new.status

    old_is_member = (
        old_status in ("member", "administrator", "creator")
        or (old_status == "restricted" and getattr(old, "is_member", False))
    )

    new_is_member = (
        new_status in ("member", "administrator", "creator")
        or (new_status == "restricted" and getattr(new, "is_member", False))
    )

    if old_is_member or not new_is_member:
        return

    member = new.user

    if member.is_bot:
        return

    print(f"[SI WELCOME] CHAT_MEMBER JOIN: {member.first_name!r}, ID={member.id}")

    data = await get_welcome(chat.id)

    if not data["enabled"]:
        print("[SI WELCOME] Welcome is disabled")
        return

    text = data["text"].replace(
        "{first_name}",
        member.first_name or "Member"
    )

    try:
        if data["video"]:
            await bot.send_video(
                chat_id=chat.id,
                video=data["video"],
                caption=text
            )
        elif data["photo"]:
            await bot.send_photo(
                chat_id=chat.id,
                photo=data["photo"],
                caption=text
            )
        else:
            await bot.send_message(
                chat_id=chat.id,
                text=text
            )

        print(f"[SI WELCOME] SENT SUCCESSFULLY: {member.id}")

    except Exception as exc:
        print(f"[SI WELCOME] SEND FAILED: {type(exc).__name__}: {exc}")
