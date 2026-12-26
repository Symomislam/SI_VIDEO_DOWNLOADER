import re
import aiosqlite
from pathlib import Path
from config.settings import get_settings

DB_PATH = Path(__file__).resolve().parents[2] / "database" / "si_video_downloader.db"

DEFAULT_CHANNELS = [
    ("SI TEAM OFFICIAL", "https://t.me/Symom_Si_Team", "@Symom_Si_Team"),
    ("CAPTION BOX", "https://t.me/Caotion_Box9", "@Caotion_Box9"),
    ("SI PROFILE PIC", "https://t.me/si_profile_pic", "@si_profile_pic"),
    ("SI CYBER TEAM", "https://t.me/Si_Cyber_Team", "@Si_Cyber_Team"),
    ("SI MUSIC GROUP", "https://t.me/Si_Music_Group", "@Si_Music_Group"),
]

def is_owner(user_id):
    return user_id == get_settings().owner_id

async def initialize_channels():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("PRAGMA table_info(required_channels)") as cur:
            columns = {r[1] for r in await cur.fetchall()}
        expected = {"id", "channel_name", "channel_link", "channel_id", "is_active"}
        if not expected.issubset(columns):
            raise RuntimeError("required_channels database schema mismatch")

        # Retire the old SI MUSIC GROUP record.
        await db.execute(
            "UPDATE required_channels SET is_active=0 WHERE lower(channel_name)=?",
            ("si music group",)
        )

        for name, link, chat_id in DEFAULT_CHANNELS:
            async with db.execute(
                "SELECT id FROM required_channels WHERE channel_link=?",
                (link,)
            ) as cur:
                row = await cur.fetchone()

            if row:
                await db.execute(
                    """UPDATE required_channels
                       SET channel_name=?, channel_id=?, is_active=1
                       WHERE id=?""",
                    (name, chat_id, row[0])
                )
            else:
                await db.execute(
                    """INSERT INTO required_channels
                       (channel_name, channel_link, channel_id, is_active, created_at)
                       VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP)""",
                    (name, link, chat_id)
                )
        await db.commit()

async def list_active_channels():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT id, channel_name, channel_link, channel_id
               FROM required_channels
               WHERE is_active=1 ORDER BY id"""
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]

async def add_required_channel(name, link):
    name, link = name.strip(), link.strip()
    match = re.fullmatch(r"https?://t\.me/([A-Za-z0-9_]{5,})/?", link)
    if not name or not match:
        raise ValueError("Public channel link required: https://t.me/channelname")

    chat_id = "@" + match.group(1)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id FROM required_channels WHERE channel_link=? OR channel_id=?",
            (link, chat_id)
        ) as cur:
            row = await cur.fetchone()

        if row:
            await db.execute(
                """UPDATE required_channels
                   SET channel_name=?, channel_link=?, channel_id=?, is_active=1
                   WHERE id=?""",
                (name, link, chat_id, row[0])
            )
            result = row[0]
        else:
            cur = await db.execute(
                """INSERT INTO required_channels
                   (channel_name, channel_link, channel_id, is_active, created_at)
                   VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP)""",
                (name, link, chat_id)
            )
            result = cur.lastrowid
        await db.commit()
    return result

async def remove_required_channel(row_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE required_channels SET is_active=0 WHERE id=? AND is_active=1",
            (row_id,)
        )
        await db.commit()
        return cur.rowcount > 0

async def check_user_membership(bot, user_id):
    # Owner never enters the verification process.
    if is_owner(user_id):
        return {"ok": True, "missing": [], "errors": []}

    channels = await list_active_channels()
    missing, errors = [], []

    for channel in channels:
        try:
            member = await bot.get_chat_member(
                chat_id=channel["channel_id"],
                user_id=user_id
            )
            status = getattr(member, "status", "")
            joined = status in ("creator", "administrator", "member")

            if status == "restricted":
                joined = bool(getattr(member, "is_member", False))

            if not joined:
                missing.append(channel)

        except Exception as exc:
            errors.append({"channel": channel, "error": str(exc)})

    return {
        "ok": bool(channels) and not missing and not errors,
        "missing": missing,
        "errors": errors
    }
