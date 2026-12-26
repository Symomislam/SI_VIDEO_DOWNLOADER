from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def verification_keyboard(channels):
    rows = []

    styles = {
        "SI TEAM OFFICIAL":
            "🌐 ║ 💠 𝙎𝙄 𝙏𝙀𝘼𝙈 𝙊𝙁𝙁𝙄𝘾𝙄𝘼𝙇 ║",
        "CAPTION BOX":
            "📝 ║ 💜 𝘾𝘼𝙋𝙏𝙄𝙊𝙉 𝘽𝙊𝙓 ║",
        "SI PROFILE PIC":
            "🖼️ ║ 💎 𝙎𝙄 𝙋𝙍𝙊𝙁𝙄𝙇𝙀 𝙋𝙄𝘾 ║",
        "SI CYBER TEAM":
            "🛡️ ║ ⚡ 𝙎𝙄 𝘾𝙔𝘽𝙀𝙍 𝙏𝙀𝘼𝙈 ║",
    }

    for channel in channels:
        name = channel["channel_name"]
        button_text = styles.get(
            name,
            f"🌈 ║ 💠 {name} ║"
        )

        rows.append([
            InlineKeyboardButton(
                text=button_text,
                url=channel["channel_link"]
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="💠 ║ ⚡ 𝙑𝙀𝙍𝙄𝙁𝙔 𝙈𝙀𝙈𝘽𝙀𝙍𝙎𝙃𝙄𝙋 ║ 💠",
            callback_data="verify_channels"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)

def premium_welcome():
    return (
        "<b>🚀 SI VIDEO DOWNLOADER</b>\n"
        "<b>━━━━━━━━━━━━━━━━━━</b>\n"
        "<b>🌟 WELCOME TO SI TEAM!</b>\n\n"
        "স্বাগতম! তোমাকে SI VIDEO DOWNLOADER-এ "
        "পেয়ে আমরা আনন্দিত। ❤️\n\n"
        "<i>Your Smart Media Download Experience Starts Here!</i>\n\n"
        "🎬 <b>Smart Media Experience</b>\n"
        "⚡ <b>Fast &amp; Easy Access</b>\n"
        "🔐 <b>Secure Membership System</b>\n\n"
        "<b>━━━━━━━━━━━━━━━━━━</b>\n"
        "💎 <b>POWERED BY SI TEAM</b>"
    )


def premium_verification_message():
    return (
        "🔐 <b>CHANNEL MEMBERSHIP VERIFICATION</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "প্রিয় ব্যবহারকারী, বটের সব সুবিধা ব্যবহার করতে "
        "নিচের Required Channel-গুলোতে সদস্য হতে হবে। ❤️\n\n"
        "📌 আগে থেকেই কোনো চ্যানেলে Join থাকলে আবার "
        "Join করার প্রয়োজন নেই।\n\n"
        "<i>Join all remaining channels and verify your membership.</i>\n\n"
        "👇 <b>JOIN THE CHANNELS BELOW</b>"
    )


def premium_success_message():
    return (
        "💎 👑 <b>SI TEAM</b> 👑 💎\n"
        "⚡ <b>SI VIDEO DOWNLOADER</b> ⚡\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎉🥳 <b>VERIFICATION SUCCESSFUL</b> 🥳🎉\n"
        "✅ <b>VERIFIED SUCCESSFULLY</b>\n\n"
        "🌟 <b>🎊 CONGRATULATIONS! 🎊</b>\n\n"
        "❤️ অভিনন্দন! তোমার সকল Required Channel Membership "
        "সফলভাবে যাচাই করা হয়েছে।\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🟢 <b>MEMBERSHIP STATUS:</b> ✅ VERIFIED\n"
        "🔓 <b>ACCESS STATUS:</b> 🚀 GRANTED\n"
        "🛡️ <b>SECURITY CHECK:</b> 💯 PASSED\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "🚀 <b>WELCOME ABOARD!</b> 🚀\n\n"
        "🎯 এখন তুমি ব্যবহার করতে পারবে SI VIDEO DOWNLOADER-এর "
        "Smart Download Experience!\n\n"
        "📥 <b>SMART VIDEO DOWNLOAD</b>\n"
        "🎵 <b>AUDIO DOWNLOAD</b>\n"
        "🎬 <b>MULTI-PLATFORM SUPPORT</b>\n"
        "⚡ <b>FAST &amp; SMART PROCESSING</b>\n"
        "💎 <b>PREMIUM DOWNLOAD EXPERIENCE</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "💠 <b>SI TEAM</b> 💠\n"
        "⚡ <b>POWERED BY SI TEAM</b> ⚡\n"
        "❤️ <i>THANK YOU FOR JOINING US</i> ❤️\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎉 <b>ENJOY YOUR DOWNLOADS!</b> 🎉"
    )
