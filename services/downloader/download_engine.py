"""SI VIDEO DOWNLOADER - asynchronous yt-dlp processing engine."""
import asyncio
import inspect
import shutil
import sys
from pathlib import Path

import aiosqlite

from config.settings import get_settings
import re
from services.downloader.link_validator import validate_video_url
from services.downloader.media_info import extract_media_info
from services.downloader.format_selector import (
    build_quality_options,
    get_quality_option,
)
from services.downloader.download_manager import (
    get_download_job,
    update_download_progress,
    complete_download_job,
    fail_download_job,
)

def parse_progress_line(line):
    prefix = "SI_PROGRESS:"
    if not line.startswith(prefix):
        return None
    parts = line[len(prefix):].strip().split("|")
    if len(parts) != 4:
        return None

    def number(value, integer=False):
        try:
            if value.strip().lower() in ("", "none", "na", "unknown"):
                return None
            result = float(value)
            return int(result) if integer else result
        except (ValueError, TypeError):
            return None

    return {
        "downloaded_bytes": number(parts[0], True) or 0,
        "total_bytes": number(parts[1], True),
        "speed": number(parts[2]),
        "eta": number(parts[3], True),
    }

def build_yt_dlp_command(url, output_dir, format_selector=None):
    url = str(url).strip()
    if not url or len(url) > 8192:
        raise ValueError("Invalid URL")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise ValueError("Control characters are not allowed in URL")

    selector = format_selector or "bestvideo+bestaudio/best"
    selector = str(selector).strip()
    if not selector or len(selector) > 500:
        raise ValueError("Invalid format selector")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in selector):
        raise ValueError("Invalid format selector")

    folder = Path(output_dir).resolve()
    folder.mkdir(parents=True, exist_ok=True)

    return [
        sys.executable, "-m", "yt_dlp",
        "--no-playlist",
        "--newline",
        "--no-warnings",
        "--restrict-filenames",
        "--no-overwrites",
        "--progress",
        "--progress-template",
        "download:SI_PROGRESS:%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.speed)s|%(progress.eta)s",
        "--print",
        "after_move:SI_FILE:%(filepath)s",
        "--paths", "home:" + str(folder),
        "--output", "%(title).180B [%(id)s].%(ext)s",
        "--format", selector,
        url,
    ]

async def _job_status(job_id, db_path):
    async with aiosqlite.connect(str(db_path)) as db:
        async with db.execute(
            "SELECT status FROM si_download_jobs WHERE id=?", (job_id,)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else None

async def _set_cancelled(job_id, db_path):
    async with aiosqlite.connect(str(db_path)) as db:
        await db.execute("""
            UPDATE si_download_jobs
            SET status='cancelled',
                completed_at=CURRENT_TIMESTAMP,
                updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status IN ('running','cancel_requested')
        """, (job_id,))
        await db.commit()

async def _stop_process(proc):
    if proc.returncode is not None:
        return
    try:
        proc.terminate()
    except ProcessLookupError:
        return
    try:
        await asyncio.wait_for(proc.wait(), timeout=5)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()

async def _notify(callback, data):
    if callback is None:
        return
    try:
        result = callback(data)
        if inspect.isawaitable(result):
            await result
    except Exception:
        # UI notification errors must not corrupt the download.
        pass


def _resolve_format_selector(media_info, requested_quality=None,
                             explicit_selector=None):
    """Resolve quality only against actual source formats."""
    options = build_quality_options(media_info)

    if not options:
        raise ValueError("No selectable video quality is available.")

    requested = None
    if requested_quality is not None:
        value = str(requested_quality).strip().lower()
        if value not in ("", "best", "maximum", "highest"):
            match = re.fullmatch(r"(\d{3,4})p?", value)
            if not match:
                raise ValueError("Invalid quality selection.")
            requested = int(match.group(1))

    if explicit_selector is not None:
        explicit_selector = str(explicit_selector).strip()
        matches = [
            item for item in options
            if item["format_selector"] == explicit_selector
        ]
        if not matches:
            raise ValueError(
                "Requested format selector is not available from the source."
            )
        selected = matches[0]
        if requested is not None and selected["height"] != requested:
            raise ValueError(
                "Format selector does not match the requested resolution."
            )
        return selected["format_selector"]

    if requested is None:
        selected = max(options, key=lambda item: item["height"])
        return selected["format_selector"]

    selected = get_quality_option(media_info, requested)
    if selected is None:
        raise ValueError(
            "Selected quality is not available in the source media."
        )
    return selected["format_selector"]

async def run_download(job_id, format_selector=None,
                       progress_callback=None, db_path=None,
                       already_claimed=False):
    """Claim and download one queued job. Returns a result dictionary."""
    settings = get_settings()
    database = Path(db_path or settings.database_path)
    job = await get_download_job(job_id, database)

    if not job:
        return {"ok": False, "reason": "job_not_found"}

    if already_claimed:
        if job["status"] != "running":
            return {"ok": False, "reason": "job_not_claimed",
                    "status": job["status"]}
    else:
        if job["status"] != "queued":
            return {"ok": False, "reason": "job_not_queued",
                    "status": job["status"]}

        # Claim only this job, atomically.
        async with aiosqlite.connect(str(database)) as db:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute("""
                UPDATE si_download_jobs
                SET status='running', started_at=CURRENT_TIMESTAMP,
                    updated_at=CURRENT_TIMESTAMP
                WHERE id=? AND status='queued'
            """, (job_id,))
            await db.commit()
            if cur.rowcount != 1:
                return {"ok": False, "reason": "job_already_claimed"}

    user_id = int(job["user_id"])
    temp_root = Path(settings.temp_path).resolve() / "si_video_jobs"
    download_root = Path(settings.download_path).resolve()

    temp_dir = (temp_root / str(user_id) / str(job_id)).resolve()
    final_dir = (download_root / str(user_id) / str(job_id)).resolve()

    # These paths are generated only from numeric database identifiers.
    temp_dir.mkdir(parents=True, exist_ok=True)
    process = None
    output_file = None
    last_error = []

    try:
        # Revalidate before invoking the downloader.
        validate_video_url(job["source_url"])

        # Resolve quality only from formats actually reported by the source.
        media_info = await extract_media_info(job["source_url"])
        selector = _resolve_format_selector(
            media_info,
            job.get("quality"),
            format_selector,
        )

        command = build_yt_dlp_command(
            job["source_url"], temp_dir, selector
        )

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )

        while True:
            status = await _job_status(job_id, database)
            if status == "cancel_requested":
                await _stop_process(process)
                await _set_cancelled(job_id, database)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return {"ok": False, "reason": "cancelled"}

            try:
                raw = await asyncio.wait_for(
                    process.stdout.readline(), timeout=1.0
                )
            except asyncio.TimeoutError:
                if process.returncode is not None:
                    break
                continue

            if not raw:
                break

            line = raw.decode("utf-8", errors="replace").strip()

            if line.startswith("SI_FILE:"):
                output_file = Path(line[len("SI_FILE:"):].strip())
                continue

            progress = parse_progress_line(line)
            if progress:
                await update_download_progress(
                    job_id,
                    progress["downloaded_bytes"],
                    progress["total_bytes"],
                    progress["speed"],
                    progress["eta"],
                    database,
                )
                await _notify(progress_callback, {
                    "job_id": job_id,
                    "status": "running",
                    **progress,
                })
            elif line:
                last_error.append(line[-500:])
                last_error = last_error[-8:]

        return_code = await process.wait()

        status = await _job_status(job_id, database)
        if status == "cancel_requested":
            await _set_cancelled(job_id, database)
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {"ok": False, "reason": "cancelled"}

        if return_code != 0:
            message = "\n".join(last_error)[-1000:]
            if not message:
                message = "yt-dlp exited with code " + str(return_code)
            await fail_download_job(job_id, message, database)
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {"ok": False, "reason": "download_failed",
                    "error": message}

        if output_file is None:
            candidates = [
                p for p in temp_dir.rglob("*")
                if p.is_file()
                and not p.name.endswith((".part", ".ytdl"))
            ]
            if candidates:
                output_file = max(candidates, key=lambda p: p.stat().st_size)

        if output_file is None or not output_file.is_file():
            message = "Download completed but output file was not found."
            await fail_download_job(job_id, message, database)
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {"ok": False, "reason": "output_missing"}

        resolved_file = output_file.resolve()
        try:
            resolved_file.relative_to(temp_dir)
        except ValueError:
            raise RuntimeError("Downloader output escaped its temporary folder")

        if resolved_file.stat().st_size <= 0:
            raise RuntimeError("Downloaded file is empty")

        final_dir.mkdir(parents=True, exist_ok=True)
        destination = final_dir / resolved_file.name
        if destination.exists():
            destination = final_dir / (
                resolved_file.stem + "_" + str(job_id) + resolved_file.suffix
            )

        shutil.move(str(resolved_file), str(destination))

        completed = await complete_download_job(
            job_id, str(destination), database
        )
        if not completed:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Job state changed before completion")

        shutil.rmtree(temp_dir, ignore_errors=True)

        await _notify(progress_callback, {
            "job_id": job_id,
            "status": "completed",
            "file_path": str(destination),
        })

        return {
            "ok": True,
            "job_id": job_id,
            "file_path": str(destination),
            "status": "completed",
        }

    except asyncio.CancelledError:
        if process is not None:
            await _stop_process(process)
        await _set_cancelled(job_id, database)
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    except Exception as exc:
        if process is not None:
            await _stop_process(process)
        await fail_download_job(job_id, str(exc), database)
        shutil.rmtree(temp_dir, ignore_errors=True)
        return {
            "ok": False,
            "reason": "engine_error",
            "error": str(exc)[:1000],
        }
