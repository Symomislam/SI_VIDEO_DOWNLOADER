"""SI VIDEO DOWNLOADER - Telegram file delivery coordinator."""

from pathlib import Path
from aiogram.types import FSInputFile


class TelegramDownloadCoordinator:
    def __init__(self, progress_service):
        self.progress_service = progress_service
        self._deliveries = {}

    def attach(self, job_id, bot, chat_id, message_id):
        job_id = int(job_id)
        self.progress_service.attach(job_id, bot, chat_id, message_id)
        self._deliveries[job_id] = {
            "bot": bot,
            "chat_id": chat_id,
            "message_id": message_id,
        }

    def detach(self, job_id):
        job_id = int(job_id)
        self._deliveries.pop(job_id, None)
        return self.progress_service.detach(job_id)

    async def _send_completed_file(self, job_id, data, entry):
        file_path = Path(str(data.get("file_path") or ""))
        if not file_path.is_file() or file_path.stat().st_size <= 0:
            raise FileNotFoundError("Completed download file is missing or empty.")

        upload = FSInputFile(str(file_path))
        caption = (
            "💎 <b>SI VIDEO DOWNLOADER</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "✅ <b>DOWNLOAD COMPLETED SUCCESSFULLY!</b>\n"
            "⚡ <b>POWERED BY SI TEAM</b>"
        )

        if file_path.suffix.lower() == ".mp4":
            await entry["bot"].send_video(
                chat_id=entry["chat_id"],
                video=upload,
                caption=caption,
                parse_mode="HTML",
            )
        else:
            await entry["bot"].send_document(
                chat_id=entry["chat_id"],
                document=upload,
                caption=caption,
                parse_mode="HTML",
            )

        thank_you = (
            "💎 <b>SI VIDEO DOWNLOADER</b> 💎\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "❤️ <b>আমাদের Bot থেকে ভিডিও ডাউনলোড করার জন্য "
            "আপনাকে অসংখ্য ধন্যবাদ!</b>\n\n"
            "🌟 <b>আমাদের সাথেই থাকবেন।</b>\n"
            "আপনার ভালোবাসা ও সহযোগিতা আমাদের অনুপ্রেরণা।\n\n"
            "⚡ <b>আপনার পরবর্তী Download-এর জন্যও "
            "SI VIDEO DOWNLOADER প্রস্তুত!</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "👑 <b>POWERED BY SI TEAM</b> 👑"
        )

        try:
            await entry["bot"].send_message(
                chat_id=entry["chat_id"],
                text=thank_you,
                parse_mode="HTML",
            )
        except Exception:
            # File delivery succeeded; thank-you failure must not undo it.
            pass

    async def handle_progress(self, data):
        if not isinstance(data, dict):
            return False
        try:
            job_id = int(data["job_id"])
        except (KeyError, TypeError, ValueError):
            return False

        status = str(data.get("status") or "running").lower()
        progress_updated = await self.progress_service.handle_progress(data)

        if status != "completed":
            return progress_updated

        entry = self._deliveries.get(job_id)
        if entry is None:
            return progress_updated

        try:
            await self._send_completed_file(job_id, data, entry)
            return True
        except Exception as exc:
            try:
                await entry["bot"].edit_message_text(
                    chat_id=entry["chat_id"],
                    message_id=entry["message_id"],
                    text=(
                        "✦ <b>SI VIDEO DOWNLOADER</b> ✦\n\n"
                        "✅ <b>DOWNLOAD COMPLETED</b>\n"
                        "⚠️ <b>TELEGRAM DELIVERY FAILED</b>\n\n"
                        "The file was downloaded, but Telegram could not deliver it.\n"
                        "<b>Reason:</b> " + str(exc)[:500] + "\n\n"
                        "✦ <b>SI TEAM</b> ✦"
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass
            return False
        finally:
            self.detach(job_id)
