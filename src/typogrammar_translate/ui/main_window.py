"""Main application window: branded sidebar, header and page stack."""

from __future__ import annotations

import ctypes
import logging
import sys

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_SUBTITLE, __version__
from ..resources import resource_path
from . import icons, theme
from .about_page import AboutPage
from .app_context import AppContext
from .models_page import ModelsPage
from .settings_page import SettingsPage
from .translate_page import TranslatePage

log = logging.getLogger(__name__)

PAGES = (
    ("translate", "Translate", "nav_translate", "Ctrl+1"),
    ("models", "Language Models", "download", "Ctrl+2"),
    ("settings", "Settings", "settings", "Ctrl+3"),
    ("about", "About", "about", "Ctrl+4"),
)


def _set_windows_titlebar(hwnd: int, caption_rgb: tuple[int, int, int], text_rgb: tuple[int, int, int]) -> None:
    """Tint the native title bar on Windows 11 (ignored on Windows 10)."""
    if sys.platform != "win32":
        return
    try:
        dwm = ctypes.windll.dwmapi

        def colorref(rgb):
            r, g, b = rgb
            return ctypes.c_uint(r | (g << 8) | (b << 16))

        for attr, rgb in ((35, caption_rgb), (36, text_rgb), (34, caption_rgb)):
            val = colorref(rgb)
            dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(val), 4)
        dark = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20, ctypes.byref(dark), 4)
    except Exception:  # pragma: no cover - cosmetic only
        pass


class Sidebar(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(250)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 26, 18, 18)
        lay.setSpacing(6)

        logo = QLabel()
        pm = QPixmap(str(resource_path("branding/logo_mark.png")))
        dpr = self.devicePixelRatioF() or 1.0
        scaled = pm.scaledToHeight(int(112 * dpr), Qt.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        logo.setPixmap(scaled)
        logo.setAlignment(Qt.AlignCenter)
        logo.setAccessibleName("TypoGrammar logo")
        brand = QLabel("TypoGrammar")
        brand.setObjectName("SidebarBrand")
        brand.setAlignment(Qt.AlignCenter)
        accent = QLabel("Translate")
        accent.setObjectName("SidebarBrandAccent")
        accent.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)
        lay.addSpacing(10)
        lay.addWidget(brand)
        lay.addWidget(accent)
        lay.addSpacing(30)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for i, (key, label, icon_name, shortcut) in enumerate(PAGES):
            b = QPushButton("  " + label)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setIcon(icons.icon(icon_name, "#FFFFFF", 24))
            b.setIconSize(icons.icon_size(24))
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"{label} ({shortcut})")
            b.setAccessibleName(label)
            b.setMinimumHeight(52)
            self.group.addButton(b, i)
            self.buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        foot = QLabel(f"v{__version__} • Offline")
        foot.setStyleSheet("color: rgba(255,255,255,0.55); font-size: 12px;")
        foot.setAlignment(Qt.AlignCenter)
        lay.addWidget(foot)


class Header(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Header")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(34, 22, 34, 18)
        text = QVBoxLayout()
        text.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("Title")
        title.setAccessibleName(APP_NAME)
        sub = QLabel(APP_SUBTITLE)
        sub.setObjectName("Subtitle")
        text.addWidget(title)
        text.addWidget(sub)
        lay.addLayout(text, 1)
        badge = QLabel(f"v{__version__}")
        badge.setObjectName("VersionBadge")
        badge.setAccessibleName(f"Version {__version__}")
        badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        lay.addWidget(badge, 0, Qt.AlignTop)


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(resource_path("icons/app_icon.ico"))))
        self.setMinimumSize(980, 660)
        self.resize(1320, 880)

        self.palette_ = theme.resolve(ctx.settings.theme)

        root = QWidget()
        root.setObjectName("Root")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.sidebar = Sidebar()
        h.addWidget(self.sidebar)

        content = QFrame()
        content.setObjectName("ContentPanel")
        v = QVBoxLayout(content)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.header = Header()
        v.addWidget(self.header)
        self.stack = QStackedWidget()
        v.addWidget(self.stack, 1)
        h.addWidget(content, 1)
        self.setCentralWidget(root)

        self.translate_page = TranslatePage(ctx, self.palette_.accent)
        self.models_page = ModelsPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.about_page = AboutPage()
        self.pages = {
            "translate": self.translate_page,
            "models": self.models_page,
            "settings": self.settings_page,
            "about": self.about_page,
        }
        for page in self.pages.values():
            self.stack.addWidget(page)

        self.sidebar.group.idClicked.connect(lambda i: self.show_page(PAGES[i][0]))
        for key, _l, _i, shortcut in PAGES:
            QShortcut(QKeySequence(shortcut), self, activated=lambda k=key: self.show_page(k))
        self.translate_page.openModelsRequested.connect(lambda: self.show_page("models"))
        ctx.navigate.connect(self.show_page)
        ctx.settings_changed.connect(self.apply_theme)

        app = QApplication.instance()
        try:
            app.styleHints().colorSchemeChanged.connect(lambda _s: self.apply_theme())
        except AttributeError:  # pragma: no cover
            pass

        if ctx.settings.window_geometry:
            try:
                self.restoreGeometry(QByteArray.fromBase64(ctx.settings.window_geometry.encode()))
            except Exception:
                pass
        self.apply_theme()
        self.show_page("translate")

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        self.sidebar.buttons[key].setChecked(True)
        if key == "translate":
            self.translate_page.source_panel.edit.setFocus()
        elif key == "settings":
            self.settings_page.sync_from_settings()
            self.settings_page.populate_voices()

    def current_page(self) -> str:
        w = self.stack.currentWidget()
        for k, p in self.pages.items():
            if p is w:
                return k
        return ""

    def apply_theme(self) -> None:
        pal = theme.resolve(self.ctx.settings.theme)
        app = QApplication.instance()
        app.setPalette(theme.qpalette(pal))
        app.setStyleSheet(theme.stylesheet(pal, self.ctx.settings.font_size))
        if pal.accent != self.palette_.accent:
            self.translate_page.set_accent(pal.accent)
        self.palette_ = pal
        _set_windows_titlebar(int(self.winId()), (3, 36, 82), (255, 255, 255))

    def showEvent(self, e):  # noqa: N802 - Qt API
        super().showEvent(e)
        _set_windows_titlebar(int(self.winId()), (3, 36, 82), (255, 255, 255))

    def closeEvent(self, e):  # noqa: N802 - Qt API
        if self.models_page.busy:
            ans = QMessageBox.question(
                self, "Model operation in progress",
                "A model download or installation is still running. Cancel it and quit?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                e.ignore()
                return
        try:
            geo = bytes(self.saveGeometry().toBase64()).decode()
            self.ctx.settings_service.update(window_geometry=geo)
        except OSError:
            pass
        self.ctx.shutdown()
        super().closeEvent(e)
