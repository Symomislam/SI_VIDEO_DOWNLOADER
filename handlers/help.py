from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router(name="help_handler")

@router.message(Command("help"))
async def help_command(message: Message):
    text = (
        "SI VIDEO DOWNLOADER - HELP\n\n"
        "/start - Start the bot\n"
        "/help - Show help\n"
        "/language - Change language\n\n"
        "More download features will be added in the next stages."
    )
    await message.answer(text)
