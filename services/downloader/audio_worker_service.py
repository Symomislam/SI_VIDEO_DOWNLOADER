"""Dedicated worker pool for SI audio download jobs."""

import asyncio
import inspect

from config.settings import get_settings
from services.downloader.audio_job_manager import (
    initialize_audio_database,
    claim_next_audio_job,
    fail_audio_job,
)


class AudioDownloadWorkerPool:
    def __init__(
        self,
        concurrency=2,
        db_path=None,
        processor=None,
        progress_callback=None,
    ):
        if not isinstance(concurrency, int) or concurrency < 1:
            raise ValueError("Concurrency must be a positive integer")

        if progress_callback is not None and not callable(progress_callback):
            raise TypeError("progress_callback must be callable")

        settings = get_settings()
        self.db_path = str(db_path or settings.database_path)
        self.concurrency = concurrency
        self.processor = processor or self._default_processor
        self.progress_callback = progress_callback
        self._tasks = []
        self._wake = asyncio.Event()
        self._stopping = False
        self._started = False

    async def _default_processor(
        self,
        job_id,
        db_path=None,
        already_claimed=False,
        progress_callback=None,
    ):
        from services.downloader.audio_engine import run_audio_download

        return await run_audio_download(
            job_id,
            db_path=db_path,
            already_claimed=already_claimed,
            progress_callback=progress_callback,
        )

    async def start(self):
        if self._started:
            return

        await initialize_audio_database(self.db_path)
        self._stopping = False
        self._started = True

        self._tasks = [
            asyncio.create_task(
                self._worker_loop(index + 1),
                name=f"SI-AUDIO-WORKER-{index + 1}",
            )
            for index in range(self.concurrency)
        ]
        self._wake.set()

    def notify_new_job(self):
        self._wake.set()

    def _accepts_callback(self):
        try:
            parameters = inspect.signature(self.processor).parameters
        except (TypeError, ValueError):
            return False

        return (
            "progress_callback" in parameters
            or any(
                item.kind == inspect.Parameter.VAR_KEYWORD
                for item in parameters.values()
            )
        )

    async def _worker_loop(self, worker_number):
        while not self._stopping:
            job = None

            try:
                job = await claim_next_audio_job(self.db_path)

                if job is None:
                    self._wake.clear()

                    try:
                        await asyncio.wait_for(
                            self._wake.wait(),
                            timeout=1.0,
                        )
                    except asyncio.TimeoutError:
                        pass

                    continue

                kwargs = {
                    "db_path": self.db_path,
                    "already_claimed": True,
                }

                if self._accepts_callback():
                    kwargs["progress_callback"] = self.progress_callback

                result = self.processor(job["id"], **kwargs)

                if inspect.isawaitable(result):
                    await result

            except asyncio.CancelledError:
                raise

            except Exception as exc:
                if job:
                    try:
                        await fail_audio_job(
                            job["id"],
                            str(exc),
                            self.db_path,
                        )
                    except Exception:
                        pass

    async def stop(self):
        if not self._started:
            return

        self._stopping = True
        self._wake.set()

        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

        self._tasks.clear()
        self._started = False

    @property
    def running(self):
        return self._started and any(
            not task.done() for task in self._tasks
        )
