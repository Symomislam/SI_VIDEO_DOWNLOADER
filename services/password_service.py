import hashlib
import hmac
import secrets
import time
import aiosqlite
from config.settings import get_settings

def _db_path():
    return get_settings().database_path

def _hash(password, salt):
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt),
        n=2**14, r=8, p=1, dklen=64
    ).hex()

async def initialize_password_database():
    async with aiosqlite.connect(_db_path()) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS si_password_config (
                id INTEGER PRIMARY KEY CHECK(id=1),
                configured INTEGER NOT NULL DEFAULT 0,
                enabled INTEGER NOT NULL DEFAULT 0,
                salt TEXT,
                password_hash TEXT,
                updated_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS si_password_unlocks (
                user_id INTEGER PRIMARY KEY,
                unlocked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS si_password_attempts (
                user_id INTEGER PRIMARY KEY,
                failures INTEGER NOT NULL DEFAULT 0,
                locked_until INTEGER NOT NULL DEFAULT 0
            )
        """)
        await db.execute("""
            INSERT OR IGNORE INTO si_password_config
                (id, configured, enabled)
            VALUES (1, 0, 0)
        """)
        await db.commit()

async def get_password_status():
    async with aiosqlite.connect(_db_path()) as db:
        async with db.execute(
            "SELECT configured, enabled FROM si_password_config WHERE id=1"
        ) as cur:
            row = await cur.fetchone()
        async with db.execute(
            "SELECT COUNT(*) FROM si_password_unlocks"
        ) as cur:
            count = (await cur.fetchone())[0]
    return {
        "configured": bool(row and row[0]),
        "enabled": bool(row and row[1]),
        "unlocked": count
    }

async def set_global_password(password):
    if not isinstance(password, str) or not password.strip():
        raise ValueError("Password cannot be empty")
    if len(password) > 128:
        raise ValueError("Password must be 128 characters or fewer")
    salt = secrets.token_bytes(16).hex()
    digest = _hash(password, salt)
    async with aiosqlite.connect(_db_path()) as db:
        await db.execute("""
            UPDATE si_password_config
            SET configured=1, enabled=1, salt=?, password_hash=?,
                updated_at=CURRENT_TIMESTAMP
            WHERE id=1
        """, (salt, digest))
        await db.commit()

async def remove_global_password():
    async with aiosqlite.connect(_db_path()) as db:
        await db.execute("""
            UPDATE si_password_config
            SET enabled=0, updated_at=CURRENT_TIMESTAMP
            WHERE id=1 AND configured=1
        """)
        await db.commit()

async def reset_all_unlocks():
    async with aiosqlite.connect(_db_path()) as db:
        cur = await db.execute("DELETE FROM si_password_unlocks")
        count = cur.rowcount
        await db.execute("DELETE FROM si_password_attempts")
        await db.commit()
    return count

async def is_unlocked(user_id):
    from services.verification.channel_service import is_owner
    if is_owner(user_id):
        return True
    status = await get_password_status()
    if status["configured"] and not status["enabled"]:
        return True
    if not status["configured"]:
        return False
    async with aiosqlite.connect(_db_path()) as db:
        async with db.execute(
            "SELECT 1 FROM si_password_unlocks WHERE user_id=?",
            (user_id,)
        ) as cur:
            return await cur.fetchone() is not None

async def get_lock_remaining(user_id):
    now = int(time.time())
    async with aiosqlite.connect(_db_path()) as db:
        async with db.execute(
            "SELECT locked_until FROM si_password_attempts WHERE user_id=?",
            (user_id,)
        ) as cur:
            row = await cur.fetchone()
    return max(0, (row[0] if row else 0) - now)

async def verify_global_password(user_id, password):
    status = await get_password_status()
    if not status["configured"]:
        return {"ok": False, "reason": "not_configured"}
    if not status["enabled"]:
        return {"ok": True, "reason": "disabled"}

    remaining = await get_lock_remaining(user_id)
    if remaining:
        return {"ok": False, "reason": "locked", "remaining": remaining}

    async with aiosqlite.connect(_db_path()) as db:
        async with db.execute(
            "SELECT salt, password_hash FROM si_password_config WHERE id=1"
        ) as cur:
            row = await cur.fetchone()

    if not row or not row[0] or not row[1]:
        return {"ok": False, "reason": "not_configured"}

    candidate = _hash(password, row[0])
    if hmac.compare_digest(candidate, row[1]):
        async with aiosqlite.connect(_db_path()) as db:
            await db.execute("""
                INSERT INTO si_password_unlocks(user_id)
                VALUES (?) ON CONFLICT(user_id) DO NOTHING
            """, (user_id,))
            await db.execute(
                "DELETE FROM si_password_attempts WHERE user_id=?",
                (user_id,)
            )
            await db.commit()
        return {"ok": True, "reason": "success"}

    now = int(time.time())
    async with aiosqlite.connect(_db_path()) as db:
        async with db.execute(
            "SELECT failures FROM si_password_attempts WHERE user_id=?",
            (user_id,)
        ) as cur:
            row = await cur.fetchone()
        failures = (row[0] if row else 0) + 1
        locked_until = now + 60 if failures >= 5 else 0
        if locked_until:
            failures = 0
        await db.execute("""
            INSERT INTO si_password_attempts(user_id, failures, locked_until)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                failures=excluded.failures,
                locked_until=excluded.locked_until
        """, (user_id, failures, locked_until))
        await db.commit()

    if locked_until:
        return {"ok": False, "reason": "locked", "remaining": 60}
    return {"ok": False, "reason": "wrong", "attempts_left": 5-failures}
