# backend/app/ingestion/runner.py
"""Job runners: how document processing is scheduled.

ThreadPoolJobRunner is used by the server. InlineJobRunner runs the job immediately in the calling
thread (useful in tests). Tests can also supply their own runner. Anything with submit() and
shutdown() works.
"""

import logging
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

logger = logging.getLogger(__name__)

ProcessFn = Callable[[uuid.UUID], None]


class JobRunner(Protocol):
    def submit(self, document_id: uuid.UUID) -> None: ...

    def shutdown(self) -> None: ...


class ThreadPoolJobRunner:
    """Runs jobs on a small background thread pool."""

    def __init__(self, process: ProcessFn, *, workers: int) -> None:
        self._process = process
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ingest")

    def submit(self, document_id: uuid.UUID) -> None:
        self._executor.submit(self._run, document_id)

    def _run(self, document_id: uuid.UUID) -> None:
        try:
            self._process(document_id)
        except Exception:
            logger.error(
                "ingestion_job_crashed", extra={"document_id": str(document_id)}, exc_info=True
            )

    def shutdown(self) -> None:
        # Queued jobs are dropped; unfinished documents are re-queued by startup recovery.
        self._executor.shutdown(wait=False, cancel_futures=True)


class InlineJobRunner:
    """Runs each job synchronously in the caller's thread."""

    def __init__(self, process: ProcessFn) -> None:
        self._process = process

    def submit(self, document_id: uuid.UUID) -> None:
        self._process(document_id)

    def shutdown(self) -> None:
        return None