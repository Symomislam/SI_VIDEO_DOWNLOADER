
import aiosqlite
from pathlib import Path

DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "database"
    / "si_video_downloader.db"
)

DEFAULT_SETTINGS = {
    "video_quality": "best",
    "video_delivery": "video",
    "audio_format": "mp3",
    "audio_delivery": "audio",
    "confirm_download": "on",
    "show_media_info": "on",
    "save_history": "on",
    "delivery_notifications": "on",
    "show_menu_emojis": "on",
}

ALLOWED_VALUES = {
    "video_quality": {"best", "high", "medium", "low"},
    "video_delivery": {"video", "document"},
    "audio_format": {"mp3", "m4a", "opus", "wav", "flac"},
    "audio_delivery": {"audio", "document"},
    "confirm_download": {"on", "off"},
    "show_media_info": {"on", "off"},
    "save_history": {"on", "off"},
    "delivery_notifications": {"on", "off"},
    "show_menu_emojis": {"on", "off"},
}


async def initialize_settings_database(db_path=None):
    path = str(db_path or DB_PATH)
    async with aiosqlite.connect(path) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER NOT NULL,
                setting_key TEXT NOT NULL,
                setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, setting_key)
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_settings_user
            ON user_settings(user_id)
        """)
        await db.commit()


async def get_user_settings(user_id, db_path=None):
    result = dict(DEFAULT_SETTINGS)
    path = str(db_path or DB_PATH)

    async with aiosqlite.connect(path) as db:
        async with db.execute(
            "SELECT setting_key, setting_value FROM user_settings WHERE user_id = ?",
            (int(user_id),)
        ) as cursor:
            rows = await cursor.fetchall()

    for key, value in rows:
        if key in ALLOWED_VALUES and value in ALLOWED_VALUES[key]:
            result[key] = value

    return result


async def set_user_setting(user_id, setting_key, setting_value, db_path=None):
    if setting_key not in ALLOWED_VALUES:
        raise ValueError("Unsupported setting key")

    value = str(setting_value)
    if value not in ALLOWED_VALUES[setting_key]:
        raise ValueError("Unsupported setting value")

    path = str(db_path or DB_PATH)
    async with aiosqlite.connect(path) as db:
        await db.execute("""
            INSERT INTO user_settings
                (user_id, setting_key, setting_value, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, setting_key) DO UPDATE SET
                setting_value = excluded.setting_value,
                updated_at = CURRENT_TIMESTAMP
        """, (int(user_id), setting_key, value))
        await db.commit()

    return True


async def reset_user_settings(user_id, db_path=None):
    path = str(db_path or DB_PATH)
    async with aiosqlite.connect(path) as db:
        cursor = await db.execute(
            "DELETE FROM user_settings WHERE user_id = ?",
            (int(user_id),)
        )
        deleted = cursor.rowcount
        await db.commit()

    return deleted
