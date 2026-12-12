"""Background jobs (model load, transcription + paste) off the UI thread."""
from __future__ import annotations

import logging
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

log = logging.getLogger(__name__)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class Job(QRunnable):
    def __init__(self, fn: Callable[[], Any]) -> None:
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self) -> None:
        try:
            self.signals.done.emit(self.fn())
        except Exception as e:  # reported to the UI, also logged
            log.exception("Background job failed")
            self.signals.failed.emit(str(e) or e.__class__.__name__)


def run_job(fn: Callable[[], Any], on_done: Callable[[Any], None],
            on_fail: Callable[[str], None]) -> Job:
    job = Job(fn)
    job.signals.done.connect(on_done)
    job.signals.failed.connect(on_fail)
    QThreadPool.globalInstance().start(job)
    return job
