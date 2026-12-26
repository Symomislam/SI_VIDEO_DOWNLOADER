import aiosqlite
from config.settings import get_settings


def _db_path():
    return str(get_settings().database_path)


async def initialize_group_management_database():
    async with aiosqlite.connect(_db_path()) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS si_group_welcome (
                chat_id INTEGER PRIMARY KEY,
                welcome_enabled INTEGER NOT NULL DEFAULT 1,
                welcome_text TEXT NOT NULL DEFAULT 'স্বাগতম {first_name}!',
                welcome_photo TEXT,
                welcome_video TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor = await db.execute(
            "PRAGMA table_info(si_group_welcome)"
        )
        columns = [row[1] for row in await cursor.fetchall()]

        if "welcome_video" not in columns:
            await db.execute(
                "ALTER TABLE si_group_welcome ADD COLUMN welcome_video TEXT"
            )

        await db.commit()


async def get_welcome(chat_id):
    async with aiosqlite.connect(_db_path()) as db:
        cursor = await db.execute("""
            SELECT welcome_enabled, welcome_text,
                   welcome_photo, welcome_video
            FROM si_group_welcome
            WHERE chat_id = ?
        """, (int(chat_id),))
        row = await cursor.fetchone()

    if row is None:
        return {
            "enabled": True,
            "text": "স্বাগতম {first_name}!",
            "photo": None,
            "video": None
        }

    return {
        "enabled": bool(row[0]),
        "text": row[1],
        "photo": row[2],
        "video": row[3]
    }


async def update_welcome(chat_id, **values):
    allowed = {
        "welcome_enabled",
        "welcome_text",
        "welcome_photo",
        "welcome_video"
    }

    if not values or not set(values).issubset(allowed):
        raise ValueError("Invalid welcome setting")

    async with aiosqlite.connect(_db_path()) as db:
        await db.execute("""
            INSERT OR IGNORE INTO si_group_welcome (chat_id)
            VALUES (?)
        """, (int(chat_id),))

        for key, value in values.items():
            await db.execute(
                f"UPDATE si_group_welcome SET {key} = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE chat_id = ?",
                (value, int(chat_id))
            )

        await db.commit()
