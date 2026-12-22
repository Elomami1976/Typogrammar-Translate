"""Language selector with a compact language-code badge for each entry.

Language codes are shown instead of national flags because a language is not
a country (e.g. Arabic, Spanish, Portuguese are spoken in many countries).
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QComboBox

from ...core import language_policy as policy

BADGE_COLORS = {
    "en": "#1F4FA3", "ar": "#0E7A4B", "fr": "#2C56C9", "es": "#C0392B", "pt": "#13805C",
    "de": "#33363B", "it": "#1E8A4C", "ru": "#2A5DB0", "id": "#C62E2E", "ja": "#B8243A",
    "zh": "#D4381E",
}


@lru_cache(maxsize=32)
def badge_icon(code: str, size: int = 30) -> QIcon:
    app = QGuiApplication.instance()
    dpr = max(app.devicePixelRatio() if app else 1.0, 1.0)
    w, h = int(size * 1.3), size
    px = QPixmap(int(w * dpr), int(h * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(BADGE_COLORS.get(code, "#33507F")))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 2, w, h - 4), 7, 7)
    f = QFont("Segoe UI")
    f.setPixelSize(int(h * 0.42))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(QRectF(0, 2, w, h - 4), Qt.AlignCenter, code.upper())
    p.end()
    return QIcon(px)


class LanguageCombo(QComboBox):
    codeChanged = Signal(str)

    def __init__(self, accessible_name: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("LangCombo")
        self.setAccessibleName(accessible_name)
        self.setIconSize(QSize(39, 30))
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(10)
        self.currentIndexChanged.connect(self._emit)
        self._suppress = False

    def set_codes(self, codes: list[str], current: str | None = None) -> None:
        self._suppress = True
        try:
            self.clear()
            for code in codes:
                lang = policy.LANGUAGES[code]
                label = lang.name
                self.addItem(badge_icon(code), label, code)
                idx = self.count() - 1
                tip = f"{lang.name} — {lang.native_name}" if lang.native_name != lang.name else lang.name
                self.setItemData(idx, tip, Qt.ToolTipRole)
                self.setItemData(idx, f"{lang.name}", Qt.AccessibleTextRole)
            if current is not None:
                i = self.findData(current)
                if i >= 0:
                    self.setCurrentIndex(i)
        finally:
            self._suppress = False
        self.setEnabled(self.count() > 1)
        self.setToolTip(
            f"{self.accessibleName()}: {self.current_name()}"
            if self.count() > 1
            else "Non-English text can only be translated into English."
        )

    def current_code(self) -> str:
        return self.currentData() or ""

    def current_name(self) -> str:
        return policy.language_name(self.current_code())

    def set_current_code(self, code: str) -> None:
        i = self.findData(code)
        if i >= 0:
            self.setCurrentIndex(i)

    def _emit(self, _index: int) -> None:
        if not self._suppress:
            self.setToolTip(f"{self.accessibleName()}: {self.current_name()}")
            self.codeChanged.emit(self.current_code())
