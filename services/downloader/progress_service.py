"""SI VIDEO DOWNLOADER - Telegram live RGB progress bridge."""

import asyncio
from services.downloader.progress_display import render_progress_message


class TelegramProgressService:
    def __init__(self, min_interval=1.8):
        if min_interval < 0:
            raise ValueError("min_interval cannot be negative")
        self.min_interval = float(min_interval)
        self._jobs = {}

    def attach(self, job_id, bot, chat_id, message_id):
        key = int(job_id)
        if bot is None:
            raise ValueError("A valid bot instance is required")
        if chat_id is None or message_id is None:
            raise ValueError("chat_id and message_id are required")

        self._jobs[key] = {
            "bot": bot,
            "chat_id": chat_id,
            "message_id": message_id,
            "last_data": {},
            "last_text": None,
            "last_status": None,
            "last_edit_at": None,
            "frame": 0,
            "lock": asyncio.Lock(),
        }

    def detach(self, job_id):
        return self._jobs.pop(int(job_id), None) is not None

    def is_attached(self, job_id):
        return int(job_id) in self._jobs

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

        async with entry["lock"]:
            if self._jobs.get(job_id) is not entry:
                return False

            merged = dict(entry["last_data"])
            merged.update(data)
            merged["job_id"] = job_id
            status = str(merged.get("status") or "running").lower()
            merged["status"] = status

            terminal = status in ("completed", "failed", "cancelled", "error")
            loop = asyncio.get_running_loop()
            now = loop.time()
            status_changed = status != entry["last_status"]
            previous = entry["last_edit_at"]

            throttled = (
                previous is not None
                and now - previous < self.min_interval
            )
            if throttled and not status_changed and not terminal:
                entry["last_data"] = merged
                return False

            frame = 0 if status == "completed" else (entry["frame"] + 1) % 20
            text = render_progress_message(merged, frame=frame)

            if text == entry["last_text"]:
                entry["last_data"] = merged
                return False

            try:
                await entry["bot"].edit_message_text(
                    chat_id=entry["chat_id"],
                    message_id=entry["message_id"],
                    text=text,
                    parse_mode="HTML",
                )
            except Exception:
                entry["last_data"] = merged
                return False

            entry["last_data"] = merged
            entry["last_text"] = text
            entry["last_status"] = status
            entry["last_edit_at"] = loop.time()
            entry["frame"] = frame
            return True
