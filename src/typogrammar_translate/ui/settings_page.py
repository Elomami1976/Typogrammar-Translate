"""Settings screen."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core import language_policy as policy
from ..services import settings_service as ss
from ..services import update_service
from .app_context import AppContext
from .widgets.language_combo import LanguageCombo


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("Card")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    t = QLabel(title)
    t.setObjectName("SectionTitle")
    lay.addWidget(t)
    return card, lay


def _muted(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("Muted")
    lbl.setWordWrap(True)
    lbl.setOpenExternalLinks(True)
    return lbl


class SettingsPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        s = ctx.settings

        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(14)

        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        col.addWidget(title)

        # --- Appearance ---
        card, lay = _card("Appearance")
        row = QHBoxLayout()
        self.theme_group = QButtonGroup(self)
        for i, (key, label) in enumerate((("system", "Use Windows setting"), ("light", "Light"),
                                          ("dark", "Dark"))):
            rb = QRadioButton(label)
            rb.setProperty("theme", key)
            rb.setChecked(s.theme == key)
            self.theme_group.addButton(rb, i)
            row.addWidget(rb)
        row.addStretch(1)
        lay.addWidget(QLabel("Theme"))
        lay.addLayout(row)
        form = QFormLayout()
        self.font_spin = QSpinBox()
        self.font_spin.setRange(ss.MIN_FONT, ss.MAX_FONT)
        self.font_spin.setValue(s.font_size)
        self.font_spin.setMaximumWidth(160)
        self.font_spin.setToolTip("Size of the text in the translation areas")
        self.font_spin.setAccessibleName("Text size")
        form.addRow("Text size", self.font_spin)
        lay.addLayout(form)
        col.addWidget(card)

        # --- Translation ---
        card, lay = _card("Translation")
        form = QFormLayout()
        dir_row = QHBoxLayout()
        self.def_src = LanguageCombo("Default source language")
        self.def_src.setObjectName("")
        self.def_tgt = LanguageCombo("Default target language")
        self.def_tgt.setObjectName("")
        self.def_src.set_codes(list(policy.SUPPORTED_CODES), s.default_source)
        self.def_tgt.set_codes(policy.allowed_targets(s.default_source), s.default_target)
        dir_row.addWidget(self.def_src)
        dir_row.addWidget(QLabel("→"))
        dir_row.addWidget(self.def_tgt)
        dir_row.addStretch(1)
        form.addRow("Default direction", dir_row)
        self.max_chars = QSpinBox()
        self.max_chars.setRange(ss.MIN_CHARS, ss.MAX_CHARS_LIMIT)
        self.max_chars.setSingleStep(500)
        self.max_chars.setValue(s.max_chars)
        self.max_chars.setGroupSeparatorShown(True)
        self.max_chars.setMaximumWidth(160)
        self.max_chars.setAccessibleName("Maximum characters per translation")
        form.addRow("Character limit", self.max_chars)
        lay.addLayout(form)
        lay.addWidget(_muted(
            "Longer texts take more time and memory. Text above the limit is never cut off "
            "silently; you are asked to shorten it instead."
        ))
        col.addWidget(card)

        # --- Models location ---
        card, lay = _card("Model storage")
        loc_row = QHBoxLayout()
        self.models_dir = QLineEdit(str(s.effective_models_dir()))
        self.models_dir.setReadOnly(True)
        self.models_dir.setAccessibleName("Models folder")
        browse = QPushButton("Change…")
        reset = QPushButton("Reset to default")
        loc_row.addWidget(self.models_dir, 1)
        loc_row.addWidget(browse)
        loc_row.addWidget(reset)
        lay.addLayout(loc_row)
        lay.addWidget(_muted(
            "Changing the folder takes effect after restarting the app. Existing models are not "
            "moved automatically; install them again or move the folders yourself while the app "
            "is closed. Protected locations such as Program Files are not allowed."
        ))
        col.addWidget(card)

        # --- Voices ---
        card, lay = _card("Speech voices")
        self.voice_table = QTableWidget(0, 3)
        self.voice_table.setHorizontalHeaderLabels(["Language", "Voice", "Engine"])
        self.voice_table.verticalHeader().setVisible(False)
        self.voice_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.voice_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.voice_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.voice_table.setMinimumHeight(260)
        self.voice_table.setAccessibleName("Installed voices by language")
        lay.addWidget(self.voice_table)
        vrow = QHBoxLayout()
        speech_settings = QPushButton("Open Windows speech settings")
        speech_settings.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("ms-settings:speech")))
        vrow.addWidget(speech_settings)
        vrow.addStretch(1)
        lay.addLayout(vrow)
        lay.addWidget(_muted(
            "Read-aloud uses voices installed in Windows. To add a voice, open Windows Settings "
            "› Time & language › Speech › Add voices (or Language & region › "
            "add the language with its speech feature). Restart TypoGrammar Translate afterwards."
        ))
        col.addWidget(card)

        # --- Updates ---
        card, lay = _card("Software updates")
        self.update_check = QCheckBox("Check for new versions when the app starts")
        self.update_check.setChecked(s.check_updates)
        lay.addWidget(self.update_check)
        urow = QHBoxLayout()
        self.check_now = QPushButton("Check now")
        self.update_status = QLabel("")
        self.update_status.setObjectName("Muted")
        self.update_status.setOpenExternalLinks(True)
        urow.addWidget(self.check_now)
        urow.addWidget(self.update_status, 1)
        lay.addLayout(urow)
        lay.addWidget(_muted(
            "Off by default. When enabled, the app sends one anonymous request to the GitHub "
            "Releases API. No translation text or personal data is sent."
        ))
        col.addWidget(card)

        # --- Privacy ---
        card, lay = _card("Privacy & offline operation")
        lay.addWidget(_muted(
            "All translation and speech happens on this computer. Your text is never sent "
            "anywhere. There is no telemetry, analytics, crash reporting or account. The internet "
            "is used only when you download models or check for updates."
        ))
        lay.addWidget(_muted(f"TypoGrammar Translate version {__version__}"))
        col.addWidget(card)
        col.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 10, 14)
        outer.addWidget(scroll)

        # --- wiring ---
        self.theme_group.idClicked.connect(self._on_theme)
        self.font_spin.valueChanged.connect(lambda v: self.ctx.save_settings(font_size=v))
        self.max_chars.valueChanged.connect(lambda v: self.ctx.save_settings(max_chars=v))
        self.def_src.codeChanged.connect(self._on_def_src)
        self.def_tgt.codeChanged.connect(self._on_def_tgt)
        browse.clicked.connect(self._browse_models)
        reset.clicked.connect(self._reset_models)
        self.update_check.toggled.connect(lambda v: self.ctx.save_settings(check_updates=v))
        self.check_now.clicked.connect(self.check_updates)
        self.populate_voices()

    # ------------------------------------------------------------------
    def _on_theme(self, idx: int) -> None:
        btn = self.theme_group.button(idx)
        self.ctx.save_settings(theme=btn.property("theme"))

    def _on_def_src(self, code: str) -> None:
        src, tgt = policy.coerce_pair(code, self.def_tgt.current_code())
        self.def_tgt.set_codes(policy.allowed_targets(src), tgt)
        self.ctx.save_settings(default_source=src, default_target=tgt)

    def _on_def_tgt(self, code: str) -> None:
        src = self.def_src.current_code()
        if policy.is_permitted(src, code):
            self.ctx.save_settings(default_source=src, default_target=code)

    def _browse_models(self) -> None:
        start = self.models_dir.text() or str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "Choose models folder", start)
        if not path:
            return
        p = Path(path)
        if not ss.is_safe_models_dir(p):
            QMessageBox.warning(self, "Folder not allowed",
                                "Choose a folder outside Program Files and Windows system folders.")
            return
        try:
            p.mkdir(parents=True, exist_ok=True)
            probe = p / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError:
            QMessageBox.warning(self, "Folder not writable",
                                "TypoGrammar Translate cannot write to this folder.")
            return
        self.ctx.save_settings(models_dir=str(p))
        self.models_dir.setText(str(p))
        QMessageBox.information(self, "Restart required",
                                "The new models folder will be used after you restart the app.")

    def _reset_models(self) -> None:
        self.ctx.save_settings(models_dir="")
        self.models_dir.setText(str(ss.default_models_dir()))

    def sync_from_settings(self) -> None:
        """Reflect settings changed elsewhere (e.g. programmatically)."""
        s = self.ctx.settings
        for btn in self.theme_group.buttons():
            btn.setChecked(btn.property("theme") == s.theme)
        for widget, value in ((self.font_spin, s.font_size), (self.max_chars, s.max_chars)):
            if widget.value() != value:
                widget.blockSignals(True)
                widget.setValue(value)
                widget.blockSignals(False)
        self.update_check.blockSignals(True)
        self.update_check.setChecked(s.check_updates)
        self.update_check.blockSignals(False)

    def populate_voices(self) -> None:
        speech = self.ctx.speech
        voices = speech.voices(timeout=3.0)
        rows = []
        for code in policy.SUPPORTED_CODES:
            matching = [v for v in voices if v.supports(code)]
            if matching:
                for v in matching:
                    rows.append((policy.language_name(code), v.name,
                                 "Windows OneCore" if v.source == "onecore" else "SAPI 5"))
            else:
                rows.append((policy.language_name(code), "No voice installed — read-aloud disabled", ""))
        if not speech.available:
            rows = [("—", "Windows speech synthesis is unavailable", "")]
        self.voice_table.setRowCount(len(rows))
        for r, (a, b, c) in enumerate(rows):
            for col, val in enumerate((a, b, c)):
                item = QTableWidgetItem(val)
                if "No voice" in b:
                    item.setForeground(Qt.gray)
                self.voice_table.setItem(r, col, item)

    def check_updates(self, on_available=None) -> None:
        """Check GitHub for a newer release (only ever called by user action/setting)."""
        self.check_now.setEnabled(False)
        self.update_status.setText("Checking…")

        def done(info: update_service.UpdateInfo) -> None:
            self.check_now.setEnabled(True)
            if info.update_available:
                self.update_status.setText(
                    f'Version {info.latest} is available. <a href="{info.url}">Download</a>')
                if on_available:
                    on_available(info)
            else:
                self.update_status.setText(f"You have the latest version ({info.current}).")

        def fail(msg: str, _exc) -> None:
            self.check_now.setEnabled(True)
            self.update_status.setText("Could not check for updates (offline or unavailable).")

        self.ctx.run("misc", lambda _p, _c: update_service.check_for_update(), done, fail)
