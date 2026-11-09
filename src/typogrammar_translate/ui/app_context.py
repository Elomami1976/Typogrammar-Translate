"""Shared application services and background task orchestration."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal

from ..core.model_manager import ModelManager
from ..core.translator import TranslationEngine
from ..services.settings_service import SettingsService
from ..services.speech_service import SpeechService
from .workers import Task, make_pool

log = logging.getLogger(__name__)


class SpeechBridge(QObject):
    """Marshals speech callbacks from the TTS thread onto the GUI thread."""

    started = Signal(str)
    finished = Signal(str)
    error = Signal(str, str)


class AppContext(QObject):
    models_changed = Signal()
    settings_changed = Signal()
    navigate = Signal(str)

    def __init__(
        self,
        settings: SettingsService,
        engine: TranslationEngine,
        manager: ModelManager,
        speech: SpeechService,
    ) -> None:
        super().__init__()
        self.settings_service = settings
        self.engine = engine
        self.manager = manager
        self.speech = speech
        self.translate_pool = make_pool(1)
        self.model_pool = make_pool(1)
        self.misc_pool = make_pool(2)
        self._tasks: dict[int, Task] = {}
        self._next_id = 0
        self.speech_bridge = SpeechBridge()
        speech.on_started = self.speech_bridge.started.emit
        speech.on_finished = self.speech_bridge.finished.emit
        speech.on_error = self.speech_bridge.error.emit

    @property
    def settings(self):
        return self.settings_service.settings

    def save_settings(self, **changes: Any) -> None:
        self.settings_service.update(**changes)
        self.engine.max_chars = self.settings.max_chars
        self.settings_changed.emit()

    def run(
        self,
        pool_name: str,
        fn: Callable[..., Any],
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[str, Exception], None] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
        on_cancel: Callable[[], None] | None = None,
    ) -> Task:
        """Run ``fn(progress, is_cancelled)`` in a background pool."""
        self._next_id += 1
        task = Task(self._next_id, fn)
        self._tasks[task.task_id] = task  # keep signals alive until delivery

        def _cleanup(tid: int) -> None:
            self._tasks.pop(tid, None)

        def _done(tid, result):
            _cleanup(tid)
            if on_done:
                on_done(result)

        def _fail(tid, msg, exc):
            _cleanup(tid)
            if on_error:
                on_error(msg, exc)

        def _cancel(tid):
            _cleanup(tid)
            if on_cancel:
                on_cancel()

        task.signals.finished.connect(_done)
        task.signals.failed.connect(_fail)
        task.signals.cancelled.connect(_cancel)
        if on_progress:
            task.signals.progress.connect(lambda _tid, d, t: on_progress(d, t))
        pool = {"translate": self.translate_pool, "model": self.model_pool}.get(pool_name, self.misc_pool)
        pool.start(task)
        return task

    def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        try:
            self.speech.shutdown()
        except Exception:
            pass
        for pool in (self.translate_pool, self.model_pool, self.misc_pool):
            pool.waitForDone(5000)
        self.engine.close()
