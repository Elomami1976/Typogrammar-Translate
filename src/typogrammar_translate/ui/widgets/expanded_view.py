"""Full-size reading view for a translation."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication, QKeySequence, QShortcut, QTextOption
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from ...core import language_policy as policy
from .text_panel import TEXT_FONT_FAMILIES


class ExpandedTranslationDialog(QDialog):
    def __init__(self, text: str, lang_code: str, font_px: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Translation — {policy.language_name(lang_code)}")
        self.setModal(True)
        self.resize(900, 640)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)

        header = QLabel(f"Translation ({policy.language_name(lang_code)})")
        header.setObjectName("SectionTitle")

        self.view = QPlainTextEdit(text)
        self.view.setReadOnly(True)
        self.view.setAccessibleName("Expanded translation")
        f = QFont()
        f.setFamilies(TEXT_FONT_FAMILIES)
        f.setPixelSize(int(font_px * 1.35))
        self.view.setFont(f)
        self.view.setStyleSheet(f"font-size: {int(font_px * 1.35)}px; padding: 16px;")
        if policy.is_rtl(lang_code):
            opt = QTextOption(self.view.document().defaultTextOption())
            opt.setTextDirection(Qt.RightToLeft)
            opt.setAlignment(Qt.AlignRight)
            self.view.document().setDefaultTextOption(opt)
            self.view.setLayoutDirection(Qt.RightToLeft)

        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.view.toPlainText()))
        close_btn = QPushButton("Close")
        close_btn.setObjectName("AccentButton")
        close_btn.clicked.connect(self.accept)
        close_btn.setDefault(True)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(copy_btn)
        row.addWidget(close_btn)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.addWidget(header)
        lay.addWidget(self.view, 1)
        lay.addLayout(row)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.reject)
