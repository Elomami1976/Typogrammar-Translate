"""Main translation screen."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core import language_policy as policy
from ..core.exceptions import ModelNotInstalledError, TypoGrammarError
from . import icons
from .app_context import AppContext
from .widgets.expanded_view import ExpandedTranslationDialog
from .widgets.language_combo import LanguageCombo
from .widgets.text_panel import TextPanel


class TranslatePage(QWidget):
    openModelsRequested = Signal()

    def __init__(self, ctx: AppContext, accent: str, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.accent = accent
        self._request_id = 0
        self._active_task = None
        self._active_snapshot: tuple[str, str, str] | None = None
        self._busy = False

        s = ctx.settings
        self.source_combo = LanguageCombo("Source language")
        self.target_combo = LanguageCombo("Target language")
        self.swap_btn = QToolButton()
        self.swap_btn.setObjectName("SwapButton")
        self.swap_btn.setIcon(icons.icon("swap", accent))
        self.swap_btn.setIconSize(icons.icon_size(26))
        self.swap_btn.setFixedSize(60, 50)
        self.swap_btn.setToolTip("Swap languages (Ctrl+Shift+S)")
        self.swap_btn.setAccessibleName("Swap languages")
        self.swap_btn.setCursor(Qt.PointingHandCursor)

        self.source_panel = TextPanel("source", accent)
        self.target_panel = TextPanel("target", accent)

        self.translate_btn = QPushButton("  Translate")
        self.translate_btn.setObjectName("PrimaryButton")
        self.translate_btn.setIcon(icons.icon("translate", "#FFFFFF", 28, "#EEF3FB"))
        self.translate_btn.setIconSize(icons.icon_size(28))
        self.translate_btn.setCursor(Qt.PointingHandCursor)
        self.translate_btn.setToolTip("Translate (Ctrl+Enter)")
        self.translate_btn.setAccessibleName("Translate")
        self.translate_btn.setMinimumHeight(56)
        self.translate_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.status = QLabel()
        self.status.setObjectName("StatusLabel")
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Status")
        self.models_link = QPushButton("Open Language Models")
        self.models_link.setObjectName("LinkButton")
        self.models_link.setCursor(Qt.PointingHandCursor)
        self.models_link.hide()
        self.models_link.clicked.connect(self.openModelsRequested)

        # --- layout ---
        lang_row = QHBoxLayout()
        lang_row.setSpacing(24)
        lang_row.addWidget(self.source_combo, 1)
        lang_row.addWidget(self.swap_btn, 0, Qt.AlignCenter)
        lang_row.addWidget(self.target_combo, 1)

        text_row = QHBoxLayout()
        text_row.setSpacing(18)
        text_row.addWidget(self.source_panel, 1)
        text_row.addWidget(self.target_panel, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.addWidget(self.translate_btn, 2)
        btn_row.addStretch(1)

        self.status.setAlignment(Qt.AlignCenter)
        self.status.setMinimumHeight(22)
        status_row = QHBoxLayout()
        status_row.addWidget(self.status, 1)
        status_row.addWidget(self.models_link, 0)

        work = QFrame()
        work.setObjectName("WorkArea")
        wl = QVBoxLayout(work)
        wl.setContentsMargins(18, 18, 18, 14)
        wl.setSpacing(16)
        wl.addLayout(lang_row)
        wl.addLayout(text_row, 1)
        wl.addLayout(btn_row)
        wl.addLayout(status_row)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 16, 14)
        outer.addWidget(work, 1)

        # --- wiring ---
        self.source_combo.set_codes(list(policy.SUPPORTED_CODES), s.default_source)
        self._apply_pair(s.default_source, s.default_target)
        self.source_combo.codeChanged.connect(self._on_source_changed)
        self.target_combo.codeChanged.connect(self._on_target_changed)
        self.swap_btn.clicked.connect(self.swap)
        self.translate_btn.clicked.connect(self._on_translate_clicked)
        self.source_panel.edit.textChanged.connect(self._on_text_changed)
        self.source_panel.clearRequested.connect(self.clear)
        self.source_panel.copyRequested.connect(lambda: self._copy(self.source_panel))
        self.target_panel.copyRequested.connect(lambda: self._copy(self.target_panel))
        self.target_panel.expandRequested.connect(self._expand)
        self.source_panel.speakRequested.connect(lambda: self._speak("source"))
        self.target_panel.speakRequested.connect(lambda: self._speak("target"))
        self.target_panel.edit.textChanged.connect(self._update_controls)
        ctx.speech_bridge.started.connect(self._on_speech_started)
        ctx.speech_bridge.finished.connect(self._on_speech_finished)
        ctx.speech_bridge.error.connect(lambda _t, m: self._set_status(m, error=True))
        ctx.models_changed.connect(self._update_controls)
        ctx.settings_changed.connect(self.apply_settings)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._on_translate_clicked)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self._on_translate_clicked)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self.swap)

        self.apply_settings()

    # ------------------------------------------------------------------
    @property
    def source(self) -> str:
        return self.source_combo.current_code()

    @property
    def target(self) -> str:
        return self.target_combo.current_code()

    def apply_settings(self) -> None:
        s = self.ctx.settings
        self.source_panel.set_font_size(s.font_size + 6)
        self.target_panel.set_font_size(s.font_size + 6)
        self._update_counter()
        self._update_controls()

    def set_accent(self, accent: str) -> None:
        self.accent = accent
        self.swap_btn.setIcon(icons.icon("swap", accent))
        for panel in (self.source_panel, self.target_panel):
            panel.accent = accent
            panel.copy_btn.setIcon(icons.icon("copy", accent))
            panel.speak_btn.setIcon(icons.icon("speaker", accent))
            if panel.clear_btn:
                panel.clear_btn.setIcon(icons.icon("close", accent))
            if panel.expand_btn:
                panel.expand_btn.setIcon(icons.icon("expand", accent))

    def _apply_pair(self, source: str, target: str) -> None:
        src, tgt = policy.coerce_pair(source, target)
        self.source_combo.blockSignals(True)
        self.source_combo.set_current_code(src)
        self.source_combo.blockSignals(False)
        self.target_combo.set_codes(policy.allowed_targets(src), tgt)
        self.source_panel.set_language(src)
        self.target_panel.set_language(tgt)
        self._update_controls()

    def set_pair(self, source: str, target: str) -> None:
        self._invalidate_output()
        self._apply_pair(source, target)

    def _on_source_changed(self, code: str) -> None:
        self.set_pair(code, self.target)

    def _on_target_changed(self, code: str) -> None:
        self._invalidate_output()
        self.target_panel.set_language(code)
        self._update_controls()

    def swap(self) -> None:
        src, tgt = self.source, self.target
        if not policy.is_permitted(tgt, src):  # pragma: no cover - always legal
            return
        out = self.target_panel.text()
        self.ctx.speech.stop()
        self.set_pair(tgt, src)
        if out:
            self.source_panel.set_text(out)
        self.target_panel.set_text("")

    def clear(self) -> None:
        self.ctx.speech.stop()
        self._cancel_active()
        self.source_panel.set_text("")
        self.target_panel.set_text("")
        self._set_status("")
        self.source_panel.edit.setFocus()

    def _invalidate_output(self) -> None:
        """Language changed: any running or shown translation is now stale."""
        self._cancel_active()
        if self.target_panel.text():
            self.target_panel.set_text("")
        self._set_status("")

    # ------------------------------------------------------------------
    def _on_text_changed(self) -> None:
        self._update_counter()
        self._update_controls()

    def _update_counter(self) -> None:
        n = len(self.source_panel.text())
        limit = self.ctx.settings.max_chars
        c = self.source_panel.counter
        c.setText(f"{n:,} / {limit:,}")
        over = n > limit
        if c.property("over") != over:
            c.setProperty("over", over)
            c.style().unpolish(c)
            c.style().polish(c)
        c.setToolTip(
            f"Text exceeds the {limit:,}-character limit by {n - limit:,}." if over
            else f"Up to {limit:,} characters can be translated at once."
        )

    def _update_controls(self) -> None:
        has_src = bool(self.source_panel.text().strip())
        has_out = bool(self.target_panel.text().strip())
        self.source_panel.copy_btn.setEnabled(bool(self.source_panel.text()))
        self.target_panel.copy_btn.setEnabled(has_out)
        if self.target_panel.expand_btn:
            self.target_panel.expand_btn.setEnabled(has_out)
        if self.source_panel.clear_btn:
            self.source_panel.clear_btn.setEnabled(bool(self.source_panel.text()) or has_out)
        self._update_speech_button(self.source_panel, self.source, has_src)
        self._update_speech_button(self.target_panel, self.target, has_out)
        if not self._busy:
            self.translate_btn.setEnabled(has_src)
        installed = self.ctx.engine.is_installed(self.source, self.target) if self.target else True
        if not installed and not self._busy:
            self._set_status(
                f"The {policy.language_name(self.source)} → "
                f"{policy.language_name(self.target)} model is not installed.",
                error=True, show_models=True,
            )
        elif self.models_link.isVisible() and installed:
            self._set_status("")

    def _update_speech_button(self, panel: TextPanel, lang: str, has_text: bool) -> None:
        speech = self.ctx.speech
        name = policy.language_name(lang)
        if not speech.available:
            panel.set_speech_available(False, "Windows speech synthesis is unavailable on this system.")
            return
        voice = speech.voice_for(lang)
        if voice is None:
            panel.set_speech_available(
                False,
                f"No {name} voice is installed. Add one in Windows Settings › Time & "
                "language › Speech.",
            )
            return
        speaking = speech.speaking_tag == panel.role
        if not has_text and not speaking:
            panel.set_speech_available(False, f"Nothing to read ({voice.name}).")
            return
        panel.set_speech_available(True, f"Read aloud with {voice.name}")

    def _set_status(self, text: str, error: bool = False, show_models: bool = False) -> None:
        self.status.setText(text)
        self.status.setObjectName("ErrorLabel" if error else "StatusLabel")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.models_link.setVisible(show_models)

    # ------------------------------------------------------------------
    def _copy(self, panel: TextPanel) -> None:
        if panel.copy_to_clipboard():
            self._set_status("Copied to clipboard.")

    def _expand(self) -> None:
        text = self.target_panel.text()
        if not text:
            return
        dlg = ExpandedTranslationDialog(text, self.target, self.ctx.settings.font_size + 6, self)
        dlg.exec()

    def _speak(self, role: str) -> None:
        panel = self.source_panel if role == "source" else self.target_panel
        lang = self.source if role == "source" else self.target
        if self.ctx.speech.speaking_tag == role:
            self.ctx.speech.stop()
            return
        if not self.ctx.speech.speak(panel.text(), lang, role):
            panel.set_speaking(False)

    def _on_speech_started(self, tag: str) -> None:
        for panel in (self.source_panel, self.target_panel):
            panel.set_speaking(panel.role == tag)

    def _on_speech_finished(self, tag: str) -> None:
        for panel in (self.source_panel, self.target_panel):
            if panel.role == tag:
                panel.set_speaking(False)
        self._update_controls()

    # ------------------------------------------------------------------
    def _on_translate_clicked(self) -> None:
        if self._busy:
            self._cancel_active()
            self._set_status("Translation cancelled.")
            return
        self.translate()

    def translate(self) -> None:
        text = self.source_panel.text()
        src, tgt = self.source, self.target
        try:
            self.ctx.engine.validate_request(text, src, tgt)
        except ModelNotInstalledError as exc:
            self._set_status(str(exc), error=True, show_models=True)
            return
        except TypoGrammarError as exc:
            self._set_status(str(exc), error=True)
            return

        self._cancel_active()
        self._request_id += 1
        rid = self._request_id
        self._active_snapshot = (text, src, tgt)
        engine = self.ctx.engine

        def work(_progress, is_cancelled):
            return engine.translate(text, src, tgt, is_cancelled)

        self._set_busy(True)
        self._set_status("Translating…")
        self._active_task = self.ctx.run(
            "translate",
            work,
            on_done=lambda result: self._on_result(rid, result),
            on_error=lambda msg, exc: self._on_error(rid, msg, exc),
            on_cancel=lambda: self._on_cancelled(rid),
        )

    def _cancel_active(self) -> None:
        if self._active_task is not None:
            self._active_task.cancel()
            self._active_task = None
        # Any in-flight result is now stale.
        self._request_id += 1
        self._set_busy(False)

    def _is_current(self, rid: int) -> bool:
        if rid != self._request_id or self._active_snapshot is None:
            return False
        return self._active_snapshot == (self.source_panel.text(), self.source, self.target)

    def _on_result(self, rid: int, result: str) -> None:
        if rid != self._request_id:
            return  # superseded by a newer request
        current = self._is_current(rid)
        self._active_task = None
        self._set_busy(False)
        if not current:
            self._set_status("The text changed during translation. Press Translate again.")
            return
        self.target_panel.set_text(result)
        self._set_status("")
        if not result.strip():
            self._set_status("The model returned an empty translation.", error=True)

    def _on_error(self, rid: int, msg: str, exc: Exception) -> None:
        if rid != self._request_id:
            return
        self._active_task = None
        self._set_busy(False)
        self._set_status(msg, error=True, show_models=isinstance(exc, ModelNotInstalledError))

    def _on_cancelled(self, rid: int) -> None:
        if rid == self._request_id:
            self._active_task = None
            self._set_busy(False)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy:
            self.translate_btn.setText("  Translating…  (click to cancel)")
            self.translate_btn.setToolTip("Cancel the running translation")
            self.translate_btn.setEnabled(True)
            self.target_panel.edit.setPlaceholderText("Translating…")
        else:
            self.translate_btn.setText("  Translate")
            self.translate_btn.setToolTip("Translate (Ctrl+Enter)")
            self.target_panel.edit.setPlaceholderText("Translation will appear here")
            self.translate_btn.setEnabled(bool(self.source_panel.text().strip()))

    @property
    def busy(self) -> bool:
        return self._busy
