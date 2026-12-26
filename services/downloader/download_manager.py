import aiosqlite
from pathlib import Path
from config.settings import get_settings

def _db_path(db_path=None):
    return str(db_path or get_settings().database_path)

async def initialize_download_database(db_path=None):
    path = _db_path(db_path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(path) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS si_download_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            platform TEXT NOT NULL,
            source_url TEXT NOT NULL,
            quality TEXT,
            status TEXT NOT NULL DEFAULT 'queued',
            progress REAL NOT NULL DEFAULT 0,
            downloaded_bytes INTEGER NOT NULL DEFAULT 0,
            total_bytes INTEGER,
            speed REAL,
            eta INTEGER,
            file_path TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            started_at TEXT,
            completed_at TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        await db.execute("""
        CREATE INDEX IF NOT EXISTS idx_si_jobs_user_created
        ON si_download_jobs(user_id, created_at)""")
        await db.execute("""
        CREATE INDEX IF NOT EXISTS idx_si_jobs_queue
        ON si_download_jobs(status, created_at, id)""")
        await db.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_si_jobs_no_duplicate
        ON si_download_jobs(user_id, source_url)
        WHERE status IN ('queued','running','cancel_requested')""")
        await db.commit()

async def create_download_job(user_id, platform, source_url, quality=None, db_path=None):
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID")
    if not str(platform).strip() or not str(source_url).strip():
        raise ValueError("Platform and URL are required")
    async with aiosqlite.connect(_db_path(db_path)) as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("""
            SELECT id,status FROM si_download_jobs
            WHERE user_id=? AND source_url=?
            AND status IN ('queued','running','cancel_requested')
            LIMIT 1
        """, (user_id, str(source_url).strip())) as cur:
            old = await cur.fetchone()
        if old:
            await db.commit()
            return {"created":False,"duplicate":True,"job_id":old[0],"status":old[1]}
        cur = await db.execute("""
            INSERT INTO si_download_jobs(user_id,platform,source_url,quality,status)
            VALUES(?,?,?,?,'queued')
        """, (user_id, str(platform).strip().lower(), str(source_url).strip(), quality))
        jid = cur.lastrowid
        await db.commit()
        return {"created":True,"duplicate":False,"job_id":jid,"status":"queued"}

async def get_download_job(job_id, db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM si_download_jobs WHERE id=?", (job_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

async def list_user_jobs(user_id, limit=20, db_path=None):
    limit = max(1, min(int(limit), 100))
    async with aiosqlite.connect(_db_path(db_path)) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM si_download_jobs WHERE user_id=?
            ORDER BY id DESC LIMIT ?
        """, (user_id, limit)) as cur:
            return [dict(x) for x in await cur.fetchall()]

async def queue_position(job_id, db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        async with db.execute(
            "SELECT created_at,id,status FROM si_download_jobs WHERE id=?", (job_id,)
        ) as cur:
            row = await cur.fetchone()
        if not row or row[2] != "queued":
            return None
        async with db.execute("""
            SELECT COUNT(*) FROM si_download_jobs
            WHERE status='queued' AND
            (created_at<? OR (created_at=? AND id<=?))
        """, (row[0],row[0],row[1])) as cur:
            return (await cur.fetchone())[0]

async def claim_next_job(db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("""
            SELECT id FROM si_download_jobs WHERE status='queued'
            ORDER BY created_at,id LIMIT 1
        """) as cur:
            row = await cur.fetchone()
        if not row:
            await db.commit()
            return None
        jid = row[0]
        await db.execute("""
            UPDATE si_download_jobs SET status='running',
            started_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='queued'
        """, (jid,))
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM si_download_jobs WHERE id=?", (jid,)) as cur:
            result = await cur.fetchone()
        await db.commit()
        return dict(result) if result else None

async def update_download_progress(job_id, downloaded_bytes, total_bytes=None,
                                   speed=None, eta=None, db_path=None):
    downloaded = max(0, int(downloaded_bytes))
    total = int(total_bytes) if total_bytes and int(total_bytes)>0 else None
    progress = min(100.0, downloaded*100.0/total) if total else 0.0
    async with aiosqlite.connect(_db_path(db_path)) as db:
        cur = await db.execute("""
            UPDATE si_download_jobs SET downloaded_bytes=?,total_bytes=?,
            progress=?,speed=?,eta=?,updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='running'
        """, (downloaded,total,progress,speed,eta,job_id))
        await db.commit()
        return cur.rowcount > 0

async def complete_download_job(job_id, file_path, db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        cur = await db.execute("""
            UPDATE si_download_jobs SET status='completed',progress=100,
            file_path=?,completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='running'
        """, (str(file_path),job_id))
        await db.commit()
        return cur.rowcount > 0

async def fail_download_job(job_id, error_message, db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        cur = await db.execute("""
            UPDATE si_download_jobs SET status='failed',error_message=?,
            completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status IN ('running','queued')
        """, (str(error_message or "Unknown error")[:1000],job_id))
        await db.commit()
        return cur.rowcount > 0

async def cancel_download_job(job_id, user_id, db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("""
            SELECT status FROM si_download_jobs WHERE id=? AND user_id=?
        """, (job_id,user_id)) as cur:
            row = await cur.fetchone()
        if not row:
            await db.commit()
            return {"ok":False,"reason":"not_found"}
        if row[0] == "queued":
            status = "cancelled"
        elif row[0] == "running":
            status = "cancel_requested"
        else:
            await db.commit()
            return {"ok":False,"reason":"not_cancellable","status":row[0]}
        await db.execute("""
            UPDATE si_download_jobs SET status=?,updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND user_id=?
        """, (status,job_id,user_id))
        await db.commit()
        return {"ok":True,"status":status}

async def recover_interrupted_jobs(db_path=None):
    async with aiosqlite.connect(_db_path(db_path)) as db:
        await db.execute("""
            UPDATE si_download_jobs SET status='queued',started_at=NULL,
            updated_at=CURRENT_TIMESTAMP WHERE status='running'
        """)
        cur = await db.execute("""
            UPDATE si_download_jobs SET status='cancelled',
            completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
            WHERE status='cancel_requested'
        """)
        await db.commit()
        return cur.rowcount
