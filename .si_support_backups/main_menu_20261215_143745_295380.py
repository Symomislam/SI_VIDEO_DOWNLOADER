from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from services.verification.channel_service import (
    check_user_membership,
    is_owner
)
from keyboards.main_menu import (
    main_menu_keyboard,
    main_menu_message,
    section_keyboard
)
from keyboards.verification import (
    verification_keyboard,
    premium_verification_message
)
from keyboards.language import language_keyboard, language_menu_text

router = Router(name="main_menu")


SECTIONS = {
    "video": (
        "🎬 <b>SI VIDEO DOWNLOAD CENTER</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💠 Select one of the 15 supported platform systems.\n\n"
        "🔎 Smart Link Validation\n"
        "🎞 Available Quality Detection\n"
        "⚡ Live RGB Download Progress\n"
        "📦 Automatic Telegram File Delivery\n\n"
        "👇 <b>SELECT A PLATFORM TO CONTINUE</b>\n\n"
        "<i>Powered by SI TEAM</i>"
    ),
    "audio": (
        "🎵 <b>AUDIO DOWNLOAD</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💠 Audio Download section is ready.\n"
        "The audio download engine will be developed "
        "in its dedicated phase.\n\n"
        "<i>SI TEAM — Smart Media Experience</i>"
    ),
    "settings": (
        "⚙️ <b>SETTINGS</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Your personal bot settings section is ready.\n"
        "Settings features will be added in a future phase."
    ),
    "language": (
        "🌐 <b>LANGUAGE</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Choose your preferred bot language.\n"
        "The complete language selection system will be "
        "developed in a future phase."
    ),
    "help": (
        "📖 <b>HELP & SUPPORT</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "Welcome to SI VIDEO DOWNLOADER Support.\n"
        "The complete help and support system will be "
        "developed in a future phase."
    ),
    "about": (
        "💎 <b>ABOUT SI TEAM</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "SI VIDEO DOWNLOADER is powered by SI TEAM.\n"
        "Official project information and developer details "
        "will be added in a future phase.\n\n"
        "⚡ <b>POWERED BY SI TEAM</b>"
    ),
}


SUPPORT_MESSAGE = (
    "💠✨ <b>SI TEAM SUPPORT</b> ✨💠\\n"
    "🌐 <b>OFFICIAL SUPPORT CENTER</b>\\n"
    "━━━━━━━━━━━━━━━━━━━━\\n"
    "🟢 <b>SUPPORT AVAILABLE</b>\\n\\n"
    "🌟👋 স্বাগতম! 💙🎉\\n\\n"
    "⚠️🚨 বট ব্যবহার করতে গিয়ে কোনো সমস্যা বা Error হলে আমাদের জানাও। 🛠️🔧\\n\\n"
    "🙋‍♂️💬 সাহায্য, প্রশ্ন, Feedback 📝 অথবা নতুন Feature-এর আইডিয়া 💡🚀 থাকলেও যোগাযোগ করতে পারো।\\n\\n"
    "📩📲 নিচের যেকোনো মাধ্যমে Message পাঠাও। 💌 আমরা তোমাকে সাহায্য করার সর্বোচ্চ চেষ্টা করব। 🤝❤️\\n\\n"
    "🌈💙 তোমার বিশ্বাসই আমাদের অনুপ্রেরণা! 🥰✨\\n\\n"
    "━━━━━━━━━━━━━━━━━━━━\\n"
    "💙 ✦ <b>SI TEAM</b> ✦ 💙\\n"
    "🚀 <b>THANK YOU FOR USING SI TEAM</b> 🚀"
)


def support_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🟢  SEND MESSAGE",
                    url="https://wa.me/8801353995959"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔵  SEND MESSAGE",
                    url="https://t.me/Symom_Si_Team_Owner"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📧  SEND MESSAGE",
                    url="mailto:symomislam903@gmail.com"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 ║ 💠 𝘽𝘼𝘾𝙆 𝙏𝙊 𝙈𝘼𝙄𝙉 𝙈𝙀𝙉𝙐 ║",
                    callback_data="menu:home"
                )
            ]
        ]
    )


async def send_main_menu(message: Message):
    await message.answer(
        main_menu_message(),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML"
    )


async def check_menu_access(user_id: int, bot, callback=None):
    if is_owner(user_id):
        return True

    result = await check_user_membership(bot, user_id)

    if result["ok"]:
        return True

    channels = list(result["missing"])
    known = {c["id"] for c in channels}

    for item in result["errors"]:
        channel = item["channel"]
        if channel["id"] not in known:
            channels.append(channel)

    if callback:
        await callback.answer(
            "🔐 Required Channel Membership is needed.",
            show_alert=True
        )
        if callback.message:
            text = premium_verification_message()
            if result["errors"]:
                text += (
                    "\n\n⚠️ <b>Some channels could not be checked.</b>\n"
                    "Please check the bot's channel admin access."
                )
            await callback.message.answer(
                text,
                reply_markup=verification_keyboard(channels),
                parse_mode="HTML"
            )

    return False


@router.message(Command("menu"))
async def menu_command(message: Message, bot):
    if not message.from_user:
        return

    if await check_menu_access(message.from_user.id, bot):
        await send_main_menu(message)


@router.callback_query(F.data.startswith("menu:"))
async def menu_navigation(callback: CallbackQuery, bot):
    if not callback.from_user:
        await callback.answer()
        return

    action = callback.data.partition(":")[2]

    # Help & Support is open to all users.
    # Other menu sections retain mandatory channel verification.
    if action != "help":
        if not await check_menu_access(
            callback.from_user.id, bot, callback
        ):
            return

    if action == "language":
        await callback.answer()
        if callback.message:
            await callback.message.answer(
                language_menu_text(),
                reply_markup=language_keyboard()
            )
        return

    if action == "help":
        await callback.answer()
        if callback.message:
            await callback.message.answer(
                SUPPORT_MESSAGE,
                reply_markup=support_keyboard(),
                parse_mode="HTML"
            )
        return

    if action == "home":
        await callback.answer("🏠 Main Menu")
        if callback.message:
            await send_main_menu(callback.message)
        return

    if action not in SECTIONS:
        await callback.answer(
            "⚠️ Invalid menu selection.",
            show_alert=True
        )
        return

    await callback.answer()

    if callback.message:
        await callback.message.answer(
            SECTIONS[action],
            reply_markup=section_keyboard(),
            parse_mode="HTML"
        )
