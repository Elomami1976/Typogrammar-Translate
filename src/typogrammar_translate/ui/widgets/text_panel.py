"""Source and target text cards used on the Translate page."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication, QTextOption
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
)

from ...core import language_policy as policy
from .. import icons

TEXT_FONT_FAMILIES = [
    "Segoe UI", "Segoe UI Variable Text", "Yu Gothic UI", "Meiryo", "MS Gothic",
    "Segoe UI Historic", "Arial", "Tahoma",
]


def make_icon_button(name: str, tooltip: str, color: str, size: int = 24) -> QToolButton:
    btn = QToolButton()
    btn.setObjectName("IconButton")
    btn.setIcon(icons.icon(name, color))
    btn.setIconSize(icons.icon_size(size))
    btn.setToolTip(tooltip)
    btn.setAccessibleName(tooltip)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setFocusPolicy(Qt.StrongFocus)
    btn.setAutoRaise(True)
    return btn


class TranslationEdit(QPlainTextEdit):
    focusChanged = Signal(bool)

    def focusInEvent(self, e):  # noqa: N802 - Qt API
        super().focusInEvent(e)
        self.focusChanged.emit(True)

    def focusOutEvent(self, e):  # noqa: N802
        super().focusOutEvent(e)
        self.focusChanged.emit(False)


class TextPanel(QFrame):
    """A rounded card with a large text area and a control row."""

    speakRequested = Signal()
    copyRequested = Signal()
    clearRequested = Signal()
    expandRequested = Signal()

    def __init__(self, role: str, accent: str, parent=None) -> None:
        super().__init__(parent)
        assert role in ("source", "target")
        self.role = role
        self.accent = accent
        self.setObjectName("TextCard")
        self.setProperty("role", role)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.edit = TranslationEdit()
        self.edit.setObjectName("TranslationText")
        self.edit.setFrameShape(QFrame.NoFrame)
        self.edit.setTabChangesFocus(True)
        self.edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.edit.focusChanged.connect(self._on_focus)
        if role == "source":
            self.edit.setPlaceholderText("Type or paste text to translate…")
            self.edit.setAccessibleName("Source text")
        else:
            self.edit.setReadOnly(True)
            self.edit.setPlaceholderText("Translation will appear here")
            self.edit.setAccessibleName("Translated text")
            self.edit.setTextInteractionFlags(
                Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
            )

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.edit, 1)
        self.clear_btn: QToolButton | None = None
        if role == "source":
            self.clear_btn = make_icon_button("close", "Clear text", accent, 20)
            self.clear_btn.clicked.connect(self.clearRequested)
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.addWidget(self.clear_btn)
            col.addStretch(1)
            top.addLayout(col)

        self.speak_btn = make_icon_button("speaker", "Read aloud", accent, 26)
        self.speak_btn.setCheckable(True)
        self.speak_btn.clicked.connect(self._on_speak_clicked)
        self.copy_btn = make_icon_button("copy", "Copy text", accent, 24)
        self.copy_btn.clicked.connect(self.copyRequested)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(10)
        self.counter: QLabel | None = None
        self.expand_btn: QToolButton | None = None
        if role == "source":
            bottom.addWidget(self.speak_btn)
            bottom.addWidget(self.copy_btn)
            bottom.addStretch(1)
            self.counter = QLabel()
            self.counter.setObjectName("Counter")
            self.counter.setAccessibleName("Character count")
            bottom.addWidget(self.counter)
        else:
            bottom.addStretch(1)
            bottom.addWidget(self.speak_btn)
            bottom.addWidget(self.copy_btn)
            self.expand_btn = make_icon_button("expand", "Expand translation", accent, 24)
            self.expand_btn.clicked.connect(self.expandRequested)
            bottom.addWidget(self.expand_btn)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 18, 14)
        lay.setSpacing(8)
        lay.addLayout(top, 1)
        lay.addLayout(bottom)

    # -- behaviour -----------------------------------------------------
    def _on_focus(self, focused: bool) -> None:
        self.setProperty("focused", focused)
        self.style().unpolish(self)
        self.style().polish(self)

    def _on_speak_clicked(self) -> None:
        # Checked state is driven by actual playback events, not the click.
        self.speak_btn.setChecked(not self.speak_btn.isChecked())
        self.speakRequested.emit()

    def set_speaking(self, speaking: bool) -> None:
        self.speak_btn.setChecked(speaking)
        self.speak_btn.setIcon(icons.icon("stop" if speaking else "speaker", self.accent))
        tip = "Stop reading" if speaking else self._speak_tip
        self.speak_btn.setToolTip(tip)

    _speak_tip = "Read aloud"

    def set_speech_available(self, available: bool, tooltip: str) -> None:
        self._speak_tip = tooltip
        self.speak_btn.setEnabled(available)
        self.speak_btn.setToolTip(tooltip)
        self.speak_btn.setAccessibleDescription(tooltip)

    def set_language(self, code: str) -> None:
        rtl = policy.is_rtl(code)
        opt = QTextOption(self.edit.document().defaultTextOption())
        opt.setTextDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)
        opt.setAlignment(Qt.AlignRight if rtl else Qt.AlignLeft)
        opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.edit.document().setDefaultTextOption(opt)
        self.edit.setLayoutDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)
        lang = policy.LANGUAGES.get(code)
        if lang:
            self.edit.setAccessibleDescription(f"Language: {lang.name}")

    def set_font_size(self, px: int) -> None:
        f = QFont()
        f.setFamilies(TEXT_FONT_FAMILIES)
        f.setPixelSize(px)
        self.edit.setFont(f)
        # The style sheet sets a size too; keep them in sync.
        self.edit.setStyleSheet(f"font-size: {px}px;")

    def text(self) -> str:
        return self.edit.toPlainText()

    def set_text(self, text: str) -> None:
        self.edit.setPlainText(text)

    def flash_copied(self) -> None:
        self.copy_btn.setIcon(icons.icon("check", self.accent))
        QTimer.singleShot(1200, lambda: self.copy_btn.setIcon(icons.icon("copy", self.accent)))

    def copy_to_clipboard(self) -> bool:
        text = self.text()
        if not text:
            return False
        QGuiApplication.clipboard().setText(text)
        self.flash_copied()
        return True
