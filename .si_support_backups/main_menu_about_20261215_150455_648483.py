from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def main_menu_keyboard():
    buttons = [
        ("🎬 ║ 💠 𝙑𝙄𝘿𝙀𝙊 𝘿𝙊𝙒𝙉𝙇𝙊𝘼𝘿 ║", "menu:video"),
        ("🎵 ║ 💜 𝘼𝙐𝘿𝙄𝙊 𝘿𝙊𝙒𝙉𝙇𝙊𝘼𝘿 ║", "menu:audio"),
        ("⚙️ ║ 💎 𝙎𝙀𝙏𝙏𝙄𝙉𝙂𝙎 ║", "menu:settings"),
        ("🌐 ║ 🌟 𝙇𝘼𝙉𝙂𝙐𝘼𝙂𝙀 ║", "menu:language"),
        ("📖 ║ 🛟 𝙃𝙀𝙇𝙋 & 𝙎𝙐𝙋𝙋𝙊𝙍𝙏 ║", "menu:help"),
        ("💎 ║ 👑 𝘼𝘽𝙊𝙐𝙏 𝙎𝙄 𝙏𝙀𝘼𝙈 ║", "menu:about"),
    ]

    rows = [
        [InlineKeyboardButton(text=text, callback_data=callback)]
        for text, callback in buttons
    ]

    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu_message():
    return (
        "💎 👑 <b>SI TEAM</b> 👑 💎\n"
        "⚡ <b>SI VIDEO DOWNLOADER</b> ⚡\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🌟 <b>MAIN MENU</b>\n"
        "<i>Your Smart Media Experience Starts Here.</i>\n\n"
        "👇 <b>SELECT A SYSTEM TO CONTINUE</b>\n\n"
        "🎬 Video Download  •  🎵 Audio Download\n"
        "⚙️ Personal Settings  •  🌐 Language\n"
        "📖 Help & Support  •  💎 SI Team Information\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "💠 <b>POWERED BY SI TEAM</b> 💠"
    )


def section_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🏠 ║ 💠 𝘽𝘼𝘾𝙆 𝙏𝙊 𝙈𝘼𝙄𝙉 𝙈𝙀𝙉𝙐 ║",
                    callback_data="menu:home"
                )
            ]
        ]
    )
