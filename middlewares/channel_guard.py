from aiogram.dispatcher.middlewares.base import BaseMiddleware
from services.verification.channel_service import (
    check_user_membership, is_owner
)
from keyboards.verification import verification_keyboard
from services.password_service import is_unlocked, get_lock_remaining
from handlers.password_access import (
    continue_after_verification, has_pending_input
)

class ChannelGuardMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        chat = getattr(event, "chat", None)

        # Group messages, including new-member events,
        # must bypass private membership/password checks.
        if chat is not None and chat.type in ("group", "supergroup"):
            return await handler(event, data)

        user = getattr(event, "from_user", None)
        if user is None or is_owner(user.id):
            return await handler(event, data)

        text = (getattr(event, "text", None) or "").strip()
        command = text.split()[0].split("@")[0] if text else ""

        if command in ("/start", "/verify"):
            return await handler(event, data)

        result = await check_user_membership(data["bot"], user.id)
        if not result["ok"]:
            channels = list(result["missing"])
            known = {c["id"] for c in channels}
            for item in result["errors"]:
                channel = item["channel"]
                if channel["id"] not in known:
                    channels.append(channel)
            await event.answer(
                "⚠️ Required Channel Membership যাচাই সম্পূর্ণ হয়নি। "
                "প্রয়োজনীয় Channel-এ Join করে VERIFY MEMBERSHIP চাপো।",
                reply_markup=verification_keyboard(channels)
            )
            return None

        if await is_unlocked(user.id):
            return await handler(event, data)

        remaining = await get_lock_remaining(user.id)
        if remaining:
            await event.answer(
                f"⛔ Password Lock সক্রিয়। {remaining} সেকেন্ড অপেক্ষা করো।"
            )
            return None

        if await has_pending_input(user.id):
            return await handler(event, data)

        await continue_after_verification(event, user.id)
        return None


class PasswordCallbackGuardMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None or is_owner(user.id):
            return await handler(event, data)

        if getattr(event, "data", None) == "verify_channels":
            return await handler(event, data)

        result = await check_user_membership(data["bot"], user.id)
        if not result["ok"]:
            await event.answer(
                "⚠️ আগে Required Channel Membership Verify করো।",
                show_alert=True
            )
            if event.message:
                channels = list(result["missing"])
                known = {c["id"] for c in channels}
                for item in result["errors"]:
                    channel = item["channel"]
                    if channel["id"] not in known:
                        channels.append(channel)
                await event.message.answer(
                    "📢 Required Channel Verification",
                    reply_markup=verification_keyboard(channels)
                )
            return None

        if await is_unlocked(user.id):
            return await handler(event, data)

        await event.answer(
            "🔐 বট ব্যবহার করতে আগে Access Password Unlock করো।",
            show_alert=True
        )
        if event.message:
            await continue_after_verification(event.message, user.id)
        return None
