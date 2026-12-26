"""SI VIDEO DOWNLOADER - isolated audio download and conversion engine."""

import asyncio
import inspect
import re
import shutil
import sys
from pathlib import Path

import aiosqlite

from config.settings import get_settings
from services.downloader.link_validator import validate_video_url
from services.downloader.audio_media_info import extract_audio_media_info
from services.downloader.audio_format_selector import get_audio_option
from services.downloader.audio_job_manager import (
    get_audio_job,
    update_audio_progress,
    complete_audio_job,
    fail_audio_job,
)

SUPPORTED_OUTPUTS = ("mp3", "m4a", "opus", "wav", "flac")


def parse_audio_progress_line(line):
    prefix = "SI_AUDIO_PROGRESS:"
    if not line.startswith(prefix):
        return None

    parts = line[len(prefix):].strip().split("|")
    if len(parts) != 4:
        return None

    def number(value, integer=False):
        try:
            value = value.strip()
            if value.lower() in ("", "none", "na", "unknown"):
                return None
            result = float(value)
            return int(result) if integer else result
        except (ValueError, TypeError, OverflowError):
            return None

    return {
        "downloaded_bytes": number(parts[0], True) or 0,
        "total_bytes": number(parts[1], True),
        "speed": number(parts[2]),
        "eta": number(parts[3], True),
    }


def build_audio_yt_dlp_command(
    url,
    output_dir,
    format_id,
    output_format="mp3",
):
    url = str(url).strip()
    if not url or len(url) > 8192:
        raise ValueError("Invalid audio URL")

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise ValueError("Control characters are not allowed in URL")

    format_id = str(format_id or "").strip()
    if not format_id or len(format_id) > 200:
        raise ValueError("Invalid audio format ID")

    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", format_id):
        raise ValueError("Unsafe audio format ID")

    output_format = str(output_format).strip().lower()
    if output_format not in SUPPORTED_OUTPUTS:
        raise ValueError("Unsupported audio output format")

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
        "download:SI_AUDIO_PROGRESS:%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.speed)s|%(progress.eta)s",
        "--print",
        "after_move:SI_AUDIO_FILE:%(filepath)s",
        "--paths", "home:" + str(folder),
        "--output", "%(title).180B [%(id)s].%(ext)s",
        "--format", format_id,
        "--extract-audio",
        "--audio-format", output_format,
        "--audio-quality", "0",
        url,
    ]


async def _job_status(job_id, db_path):
    async with aiosqlite.connect(str(db_path)) as db:
        async with db.execute(
            "SELECT status FROM si_audio_jobs WHERE id=?",
            (job_id,),
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def _set_audio_cancelled(job_id, db_path):
    async with aiosqlite.connect(str(db_path)) as db:
        await db.execute("""
            UPDATE si_audio_jobs
            SET status='cancelled',
                completed_at=CURRENT_TIMESTAMP,
                updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status IN ('running','cancel_requested')
        """, (job_id,))
        await db.commit()


async def _stop_process(process):
    if process is None or process.returncode is not None:
        return

    try:
        process.terminate()
    except ProcessLookupError:
        return

    try:
        await asyncio.wait_for(process.wait(), timeout=5)
    except asyncio.TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()


async def _notify(callback, data):
    if callback is None:
        return
    try:
        result = callback(data)
        if inspect.isawaitable(result):
            await result
    except Exception:
        # Telegram UI failures must not corrupt the audio job.
        pass


async def run_audio_download(
    job_id,
    progress_callback=None,
    db_path=None,
    already_claimed=False,
):
    """Download and convert one audio job using its dedicated queue."""
    settings = get_settings()
    database = Path(db_path or settings.database_path)

    job = await get_audio_job(job_id, database)
    if not job:
        return {"ok": False, "reason": "job_not_found"}

    if already_claimed:
        if job["status"] != "running":
            return {
                "ok": False,
                "reason": "job_not_claimed",
                "status": job["status"],
            }
    else:
        if job["status"] != "queued":
            return {
                "ok": False,
                "reason": "job_not_queued",
                "status": job["status"],
            }

        async with aiosqlite.connect(str(database)) as db:
            await db.execute("BEGIN IMMEDIATE")
            cur = await db.execute("""
                UPDATE si_audio_jobs
                SET status='running',
                    started_at=CURRENT_TIMESTAMP,
                    updated_at=CURRENT_TIMESTAMP
                WHERE id=? AND status='queued'
            """, (job_id,))
            await db.commit()
            if cur.rowcount != 1:
                return {"ok": False, "reason": "job_already_claimed"}

    user_id = int(job["user_id"])
    output_format = str(job.get("output_format") or "mp3").lower()
    if output_format not in SUPPORTED_OUTPUTS:
        await fail_audio_job(
            job_id, "Unsupported audio output format.", database
        )
        return {"ok": False, "reason": "unsupported_output"}

    temp_root = Path(settings.temp_path).resolve() / "si_audio_jobs"
    download_root = Path(settings.download_path).resolve()
    temp_dir = (temp_root / str(user_id) / str(job_id)).resolve()
    final_dir = (download_root / str(user_id) / "audio" / str(job_id)).resolve()

    temp_dir.mkdir(parents=True, exist_ok=True)
    process = None
    output_file = None
    last_error = []

    try:
        safe_url = validate_video_url(job["source_url"])
        media_info = await extract_audio_media_info(safe_url)

        selected = get_audio_option(
            media_info,
            job.get("quality"),
        )

        if selected is None:
            raise ValueError(
                "Selected audio format is not available from the source."
            )

        command = build_audio_yt_dlp_command(
            safe_url,
            temp_dir,
            selected["format_id"],
            output_format,
        )

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )

        while True:
            status = await _job_status(job_id, database)
            if status in ("cancel_requested", "cancelled"):
                await _stop_process(process)
                await _set_audio_cancelled(job_id, database)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return {"ok": False, "reason": "cancelled"}

            try:
                raw = await asyncio.wait_for(
                    process.stdout.readline(),
                    timeout=1.0,
                )
            except asyncio.TimeoutError:
                if process.returncode is not None:
                    break
                continue

            if not raw:
                break

            line = raw.decode("utf-8", errors="replace").strip()

            if line.startswith("SI_AUDIO_FILE:"):
                output_file = Path(
                    line[len("SI_AUDIO_FILE:"):].strip()
                )
                continue

            progress = parse_audio_progress_line(line)
            if progress:
                await update_audio_progress(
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
        if status in ("cancel_requested", "cancelled"):
            await _set_audio_cancelled(job_id, database)
            shutil.rmtree(temp_dir, ignore_errors=True)
            return {"ok": False, "reason": "cancelled"}

        if return_code != 0:
            message = "\n".join(last_error)[-1000:]
            if not message:
                message = "yt-dlp exited with code " + str(return_code)
            await fail_audio_job(job_id, message, database)
            shutil.rmtree(temp_dir, ignore_errors=True)
            await _notify(progress_callback, {
                "job_id": job_id,
                "status": "failed",
            })
            return {
                "ok": False,
                "reason": "download_failed",
                "error": message,
            }

        if output_file is None:
            candidates = [
                item for item in temp_dir.rglob("*")
                if item.is_file()
                and not item.name.endswith((".part", ".ytdl"))
                and item.suffix.lower() == "." + output_format
            ]
            if candidates:
                output_file = max(
                    candidates,
                    key=lambda item: item.stat().st_size,
                )

        if output_file is None or not output_file.is_file():
            raise RuntimeError(
                "Audio conversion completed but output file was not found."
            )

        resolved_file = output_file.resolve()
        try:
            resolved_file.relative_to(temp_dir)
        except ValueError:
            raise RuntimeError(
                "Audio output escaped its temporary folder."
            )

        if resolved_file.stat().st_size <= 0:
            raise RuntimeError("Downloaded audio file is empty.")

        if resolved_file.suffix.lower() != "." + output_format:
            raise RuntimeError(
                "Audio output extension does not match requested format."
            )

        final_dir.mkdir(parents=True, exist_ok=True)
        destination = final_dir / resolved_file.name

        if destination.exists():
            destination = final_dir / (
                resolved_file.stem + "_" + str(job_id) + resolved_file.suffix
            )

        shutil.move(str(resolved_file), str(destination))

        completed = await complete_audio_job(
            job_id,
            str(destination),
            database,
        )
        if not completed:
            destination.unlink(missing_ok=True)
            raise RuntimeError("Audio job state changed before completion.")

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
        await _set_audio_cancelled(job_id, database)
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    except Exception as exc:
        if process is not None:
            await _stop_process(process)

        await fail_audio_job(job_id, str(exc), database)
        shutil.rmtree(temp_dir, ignore_errors=True)

        await _notify(progress_callback, {
            "job_id": job_id,
            "status": "failed",
        })

        return {
            "ok": False,
            "reason": "engine_error",
            "error": str(exc)[:1000],
        }
