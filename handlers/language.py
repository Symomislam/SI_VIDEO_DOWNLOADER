from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from services.user_service import register_user, set_user_language
from keyboards.language import language_keyboard, language_menu_text
from services.i18n import LANGUAGES, t

router = Router(name="language_handler")


@router.message(Command("language"))
async def language_command(message: Message):
    user = message.from_user
    if user is None:
        return

    await register_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name
    )

    await message.answer(
        language_menu_text(),
        reply_markup=language_keyboard()
    )


@router.callback_query(F.data.startswith("silang:"))
async def language_selection(callback: CallbackQuery):
    user = callback.from_user
    if user is None:
        await callback.answer()
        return

    language = callback.data.split(":", 1)[1]

    if language not in LANGUAGES:
        await callback.answer(
            "ভুল ভাষা নির্বাচন করা হয়েছে।",
            show_alert=True
        )
        return

    try:
        await register_user(
            user_id=user.id,
            username=user.username,
            first_name=user.first_name
        )

        await set_user_language(user.id, language)

        await callback.answer("ভাষা সংরক্ষিত হয়েছে!")

        if callback.message:
            await callback.message.edit_text(
                "✅ ভাষা সফলভাবে সংরক্ষণ করা হয়েছে।\n"
                f"🌐 নির্বাচিত ভাষা: {LANGUAGES[language]}\n\n"
                "অন্যান্য বট মেসেজে এই ভাষা কার্যকর করতে সংশ্লিষ্ট "
                "Handler-গুলোতেও Translation সংযুক্ত করতে হবে।"
            )

    except Exception:
        await callback.answer(
            "ভাষা সংরক্ষণ করা যায়নি। আবার চেষ্টা করুন।",
            show_alert=True
        )
        raise
