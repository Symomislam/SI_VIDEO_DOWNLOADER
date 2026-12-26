import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "database" / "si_video_downloader.db"

async def register_user(user_id, username=None, first_name=None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users
                (user_id, username, first_name, language, is_active, created_at)
            VALUES (?, ?, ?, 'bn', 1, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                is_active = 1
            """,
            (user_id, username, first_name)
        )
        await db.commit()

async def set_user_language(user_id, language):
    if language not in (
        "bn", "en", "hi", "ur", "ar", "es",
        "fr", "de", "pt", "ru", "zh", "ja"
    ):
        raise ValueError("Unsupported language")

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET language = ? WHERE user_id = ?",
            (language, user_id)
        )
        await db.commit()

async def get_user_language(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT language FROM users WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            row = await cursor.fetchone()

    return row[0] if row else "bn"
