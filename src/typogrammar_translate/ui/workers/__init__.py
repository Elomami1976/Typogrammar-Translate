"""Background task helpers that keep the GUI thread responsive."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from ...core.exceptions import OperationCancelledError, TypoGrammarError

log = logging.getLogger(__name__)


class TaskSignals(QObject):
    progress = Signal(object, int, int)  # task_id, done, total
    finished = Signal(object, object)  # task_id, result
    failed = Signal(object, str, object)  # task_id, message, exception
    cancelled = Signal(object)  # task_id


class Task(QRunnable):
    """Run ``fn(progress, is_cancelled)`` on a worker thread.

    ``progress(done, total)`` and ``is_cancelled()`` are passed to ``fn``.
    Results are delivered through Qt signals (queued to the GUI thread).
    """

    def __init__(self, task_id: Any, fn: Callable[..., Any]) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.task_id = task_id
        self.fn = fn
        self.signals = TaskSignals()
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def is_cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self) -> None:  # noqa: D401 - Qt API
        signals = self.signals
        try:
            result = self.fn(lambda d, t: signals.progress.emit(self.task_id, d, t), self.is_cancelled)
        except OperationCancelledError:
            signals.cancelled.emit(self.task_id)
        except TypoGrammarError as exc:
            signals.failed.emit(self.task_id, str(exc), exc)
        except Exception as exc:  # unexpected: never crash the worker thread
            log.exception("Background task failed")
            signals.failed.emit(self.task_id, f"Unexpected error: {type(exc).__name__}", exc)
        else:
            if self._cancel.is_set():
                signals.cancelled.emit(self.task_id)
            else:
                signals.finished.emit(self.task_id, result)


def make_pool(max_threads: int = 1) -> QThreadPool:
    pool = QThreadPool()
    pool.setMaxThreadCount(max_threads)
    return pool
