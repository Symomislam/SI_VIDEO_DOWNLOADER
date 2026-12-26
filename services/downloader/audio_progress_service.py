"""Independent Telegram progress service for SI Audio Downloader."""

import asyncio
from services.downloader.audio_progress_display import render_audio_progress_message


class TelegramAudioProgressService:
    def __init__(self, min_interval=1.8):
        self.min_interval = max(0.0, float(min_interval))
        self._jobs = {}

    def attach(self, job_id, bot, chat_id, message_id):
        job_id = int(job_id)
        self._jobs[job_id] = {
            "bot": bot,
            "chat_id": chat_id,
            "message_id": message_id,
            "last_update": 0.0,
            "frame": 0,
            "lock": asyncio.Lock(),
        }

    def detach(self, job_id):
        return self._jobs.pop(int(job_id), None) is not None

    async def handle_progress(self, data):
        if not isinstance(data, dict):
            return False

        try:
            job_id = int(data["job_id"])
        except (KeyError, TypeError, ValueError):
            return False

        entry = self._jobs.get(job_id)
        if entry is None:
            return False

        status = str(data.get("status") or "running").lower()
        terminal = status in (
            "completed", "failed", "error", "cancelled", "cancel_requested"
        )

        async with entry["lock"]:
            if self._jobs.get(job_id) is not entry:
                return False

            loop = asyncio.get_running_loop()
            now = loop.time()

            if not terminal and now - entry["last_update"] < self.min_interval:
                return False

            entry["frame"] = (entry["frame"] + 1) % 20
            text = render_audio_progress_message(data, entry["frame"])

            try:
                await entry["bot"].edit_message_text(
                    chat_id=entry["chat_id"],
                    message_id=entry["message_id"],
                    text=text,
                    parse_mode="HTML",
                )
                entry["last_update"] = now
                return True
            except Exception:
                # Telegram may reject unchanged or expired progress messages.
                return False
