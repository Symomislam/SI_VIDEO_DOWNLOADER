from aiogram.dispatcher.middlewares.base import BaseMiddleware
from services.verification.channel_service import (
    check_user_membership, is_owner
)
from keyboards.verification import verification_keyboard

class ChannelGuardMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)

        # Owner is completely exempt.
        if is_owner(user.id):
            return await handler(event, data)

        text = (getattr(event, "text", None) or "").strip()
        command = text.split()[0].split("@")[0] if text else ""

        if command in ("/start", "/verify"):
            return await handler(event, data)

        result = await check_user_membership(data["bot"], user.id)
        if result["ok"]:
            return await handler(event, data)

        # Only show channels the user has not verified as a member of.
        channels = list(result["missing"])
        known = {c["id"] for c in channels}
        for item in result["errors"]:
            channel = item["channel"]
            if channel["id"] not in known:
                channels.append(channel)

        if result["errors"]:
            message = (
                "কিছু চ্যানেলের Membership যাচাই করা যাচ্ছে না। "
                "বটের Admin Access পরীক্ষা করুন।"
            )
        else:
            message = (
                "নিচের যেসব চ্যানেলে Join নেই, শুধু সেগুলোতে Join করুন। "
                "তারপর VERIFY MEMBERSHIP চাপুন।"
            )

        await event.answer(
            message,
            reply_markup=verification_keyboard(channels)
        )
        return None
