
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


CATEGORIES = {
    "video": "🎬 Video Preferences",
    "audio": "🎵 Audio Preferences",
    "download": "📥 Download Preferences",
    "delivery": "📤 Delivery Preferences",
    "interface": "🎨 Interface Preferences",
    "privacy": "🔐 Privacy & Data",
}


def _button(text, callback):
    return InlineKeyboardButton(text=text, callback_data=callback)


def settings_home_keyboard():
    rows = [
        [_button("🎬 VIDEO SETTINGS", "siset:category:video")],
        [_button("🎵 AUDIO SETTINGS", "siset:category:audio")],
        [_button("📥 DOWNLOAD SETTINGS", "siset:category:download")],
        [_button("📤 DELIVERY SETTINGS", "siset:category:delivery")],
        [_button("🎨 INTERFACE SETTINGS", "siset:category:interface")],
        [_button("🔐 PRIVACY & DATA", "siset:category:privacy")],
        [_button("🏠 MAIN MENU", "menu:home")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def settings_category_keyboard(category):
    if category not in CATEGORIES:
        raise ValueError("Unknown settings category")

    rows = [
        [_button("⚙️ OPEN OPTIONS", f"siset:options:{category}")],
        [_button("🔙 SETTINGS HOME", "siset:home")],
        [_button("🏠 MAIN MENU", "menu:home")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def setting_options_keyboard(category, current):
    definitions = {
        "video": [
            ("video_quality", [
                ("Best", "best"), ("High", "high"),
                ("Medium", "medium"), ("Low", "low")
            ]),
            ("video_delivery", [
                ("Video", "video"), ("Document", "document")
            ]),
        ],
        "audio": [
            ("audio_format", [
                ("MP3", "mp3"), ("M4A", "m4a"),
                ("OPUS", "opus"), ("WAV", "wav"),
                ("FLAC", "flac")
            ]),
        ],
        "download": [
            ("confirm_download", [("ON", "on"), ("OFF", "off")]),
            ("show_media_info", [("ON", "on"), ("OFF", "off")]),
            ("save_history", [("ON", "on"), ("OFF", "off")]),
        ],
        "delivery": [
            ("video_delivery", [
                ("Video", "video"), ("Document", "document")
            ]),
            ("audio_delivery", [
                ("Audio", "audio"), ("Document", "document")
            ]),
            ("delivery_notifications", [
                ("ON", "on"), ("OFF", "off")
            ]),
        ],
        "interface": [
            ("show_menu_emojis", [("ON", "on"), ("OFF", "off")]),
        ],
        "privacy": [],
    }

    if category not in definitions:
        raise ValueError("Unknown settings category")

    rows = []
    for key, choices in definitions[category]:
        rows.append([_button(
            f"✦ {key.replace('_', ' ').title()}",
            f"siset:info:{key}"
        )])
        choice_row = []
        for label, value in choices:
            marker = "✓ " if current.get(key) == value else ""
            choice_row.append(_button(
                marker + label,
                f"siset:set:{key}:{value}"
            ))
        rows.append(choice_row)

    if category == "privacy":
        rows.append([_button("🧹 RESET MY SETTINGS", "siset:reset:confirm")])

    rows.extend([
        [_button("🔙 SETTINGS HOME", "siset:home")],
        [_button("🏠 MAIN MENU", "menu:home")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reset_confirmation_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            _button("✅ CONFIRM RESET", "siset:reset:yes"),
            _button("❌ CANCEL", "siset:reset:no"),
        ],
        [_button("🔙 SETTINGS HOME", "siset:home")],
    ])
