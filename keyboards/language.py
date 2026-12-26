from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from services.i18n import LANGUAGES

def language_keyboard():
    codes = list(LANGUAGES)
    rows = []
    for index in range(0, len(codes), 2):
        rows.append([
            InlineKeyboardButton(
                text=LANGUAGES[code],
                callback_data=f"silang:{code}"
            )
            for code in codes[index:index + 2]
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def language_menu_text():
    return "🌐 ভাষা নির্বাচন করুন\n\nআপনার পছন্দের ভাষা নির্বাচন করুন:"
