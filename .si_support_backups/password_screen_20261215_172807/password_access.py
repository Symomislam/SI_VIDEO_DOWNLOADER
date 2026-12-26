from urllib.parse import quote
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.filters.base import Filter
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton
)
from services.verification.channel_service import is_owner
from services.password_service import (
    get_password_status, set_global_password,
    remove_global_password, reset_all_unlocks,
    is_unlocked, verify_global_password, get_lock_remaining
)
from keyboards.verification import premium_welcome, premium_success_message
from handlers.main_menu import send_main_menu

router = Router(name="password_access")
_pending_users = set()
_pending_owner = set()

OWNER_USERNAME = "SYMOM_SI_TEAM_OWNER"
OWNER_DISPLAY = "𝐒𝐘𝐌𝐎𝐌 | 𝐎𝐖𝐍𝐄𝐑 𝐎𝐅 [𝐒𝐈™] ✸"
CONTACT_MESSAGE = (
    "আসসালামু আলাইকুম। 👋\\n\\n"
    "💎 আমি SI VIDEO DOWNLOADER বটটি ব্যবহার করতে চাই।\\n\\n"
    "🔐 বটটি Unlock করে ব্যবহার করার জন্য আমার একটি Access Password প্রয়োজন।\\n\\n"
    "অনুগ্রহ করে আমাকে বটের বর্তমান Password প্রদান করবেন।\\n\\n"
    "ধন্যবাদ। ❤️"
)

async def has_pending_input(user_id):
    return user_id in _pending_users

async def continue_after_verification(message, user_id):
    if is_owner(user_id):
        await message.answer(
            premium_welcome() +
            "\\n\\n👑 <b>OWNER ACCESS ACTIVATED</b>",
            parse_mode="HTML"
        )
        await send_main_menu(message)
        return

    if await is_unlocked(user_id):
        await message.answer(
            premium_welcome() +
            "\\n\\n🔓 <b>ACCESS UNLOCKED</b>",
            parse_mode="HTML"
        )
        await send_main_menu(message)
        return

    status = await get_password_status()
    _pending_users.add(user_id)
    if not status["configured"]:
        text = (
            "🔐 <b>ACCESS PASSWORD NOT READY</b>\\n"
            "━━━━━━━━━━━━━━━━━━\\n\\n"
            "✅ Channel Membership Verified\\n"
            "⏳ Owner এখনো Global Password সেট করেননি।\\n"
            "Owner Password সেট করার পর আবার চেষ্টা করুন।\\n\\n"
            "👑 <b>OWNER:</b> "
            f'<a href="https://t.me/{OWNER_USERNAME}">{OWNER_DISPLAY}</a>'
        )
    else:
        text = (
            "🔐 <b>ACCESS PASSWORD REQUIRED</b>\\n"
            "━━━━━━━━━━━━━━━━━━\\n\\n"
            "✅ <b>CHANNEL MEMBERSHIP VERIFIED</b>\\n"
            "💎 তোমার Membership সফলভাবে যাচাই হয়েছে।\\n\\n"
            "🔑 বট Unlock করতে Owner-এর দেওয়া Access Password "
            "সাধারণ Message হিসেবে পাঠাও।\\n\\n"
            "👑 <b>OWNER:</b> "
            f'<a href="https://t.me/{OWNER_USERNAME}">{OWNER_DISPLAY}</a>\\n'
            "━━━━━━━━━━━━━━━━━━"
        )

    url = (
        "https://t.me/" + OWNER_USERNAME +
        "?text=" + quote(CONTACT_MESSAGE, safe="")
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="🟩 TAP TO MESSAGE 🟩",
            url=url
        )
    ]])
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

class PendingPasswordFilter(Filter):
    async def __call__(self, message: Message):
        user = message.from_user
        if not user:
            return False
        return (
            user.id in _pending_users or
            (is_owner(user.id) and user.id in _pending_owner)
        )

@router.message(Command("setpassword"))
async def owner_setpassword(message: Message):
    user = message.from_user
    if not user or not is_owner(user.id):
        return
    _pending_owner.add(user.id)
    await message.answer(
        "🔐 <b>SET GLOBAL ACCESS PASSWORD</b>\\n\\n"
        "এখন তোমার নতুন Password একটি সাধারণ Message হিসেবে পাঠাও।\\n"
        "Password ১–১২৮ অক্ষরের মধ্যে হতে পারবে।\\n"
        "বাতিল করতে /cancel লিখো।",
        parse_mode="HTML"
    )

@router.message(Command("cancel"))
async def owner_cancel(message: Message):
    user = message.from_user
    if user and is_owner(user.id) and user.id in _pending_owner:
        _pending_owner.discard(user.id)
        await message.answer("❎ Password setup cancelled.")
    elif user:
        _pending_users.discard(user.id)
        await message.answer("Password input cancelled. /start দিয়ে আবার শুরু করো।")

@router.message(Command("passwordstatus"))
async def owner_passwordstatus(message: Message):
    user = message.from_user
    if not user or not is_owner(user.id):
        return
    status = await get_password_status()
    if not status["configured"]:
        state = "NOT SET — প্রথমে /setpassword চালাও"
    elif status["enabled"]:
        state = "ACTIVE"
    else:
        state = "DISABLED"
    await message.answer(
        "💎 <b>SI GLOBAL PASSWORD STATUS</b>\\n\\n"
        f"🔐 Protection: <b>{state}</b>\\n"
        f"👥 Unlocked Members: <b>{status['unlocked']}</b>",
        parse_mode="HTML"
    )

@router.message(Command("removepassword"))
async def owner_removepassword(message: Message):
    user = message.from_user
    if not user or not is_owner(user.id):
        return
    status = await get_password_status()
    if not status["configured"]:
        await message.answer("ℹ️ এখনো কোনো Password সেট করা হয়নি।")
        return
    await remove_global_password()
    await message.answer(
        "🔓 Global Password Protection disabled.\\n"
        "সদস্যরা এখন Password ছাড়াই প্রবেশ করতে পারবে।"
    )

@router.message(Command("resetunlocks"))
async def owner_resetunlocks(message: Message):
    user = message.from_user
    if not user or not is_owner(user.id):
        return
    count = await reset_all_unlocks()
    await message.answer(
        f"🔄 <b>UNLOCK RESET COMPLETE</b>\\n"
        f"মোট {count} জনের Unlock বাতিল করা হয়েছে।",
        parse_mode="HTML"
    )

@router.message(PendingPasswordFilter(), F.text)
async def receive_password(message: Message):
    user = message.from_user
    if not user:
        return
    value = (message.text or "").strip()
    if not value:
        await message.answer("❌ Password খালি রাখা যাবে না।")
        return

    if is_owner(user.id) and user.id in _pending_owner:
        try:
            await set_global_password(value)
        except Exception as exc:
            await message.answer(f"❌ Password সেট করা যায়নি: {exc}")
            return
        _pending_owner.discard(user.id)
        await message.answer(
            "✅ <b>GLOBAL PASSWORD SET SUCCESSFULLY</b>\\n\\n"
            "🔐 Password এখন সক্রিয়।\\n"
            "আগের Unlock করা সদস্যদের Access বজায় থাকবে।",
            parse_mode="HTML"
        )
        return

    if is_owner(user.id):
        return

    remaining = await get_lock_remaining(user.id)
    if remaining:
        await message.answer(
            f"⛔ অনেকবার ভুল Password দেওয়া হয়েছে। "
            f"{remaining} সেকেন্ড পর আবার চেষ্টা করো।"
        )
        return

    result = await verify_global_password(user.id, value)
    if result["ok"]:
        _pending_users.discard(user.id)
        await message.answer(
            "🎉 <b>PASSWORD ACCEPTED — ACCESS UNLOCKED</b>\\n\\n"
            "তোমার Access সফলভাবে সক্রিয় হয়েছে। ❤️",
            parse_mode="HTML"
        )
        await message.answer(
            premium_welcome(),
            parse_mode="HTML"
        )
        await send_main_menu(message)
    elif result["reason"] == "not_configured":
        await message.answer(
            "⏳ Owner এখনো Global Password সেট করেননি। পরে আবার চেষ্টা করো।"
        )
    elif result["reason"] == "locked":
        await message.answer(
            f"⛔ ৫ বার ভুল Password। {result.get('remaining',60)} সেকেন্ড অপেক্ষা করো।"
        )
    else:
        await message.answer(
            "❌ ভুল Password। "
            f"আরও {result.get('attempts_left',0)} বার চেষ্টা করতে পারবে।"
        )
