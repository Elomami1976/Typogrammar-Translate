"""Line icons rendered from inline SVG so they stay crisp at any DPI scale."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_STROKE = (
    'fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
)

_PATHS: dict[str, str] = {
    "swap": '<path d="M4 8h15M15 4l4 4-4 4"/><path d="M20 16H5M9 12l-4 4 4 4"/>',
    "speaker": '<path d="M4 9.5h3.5L12 5.5v13L7.5 14.5H4z"/>'
               '<path d="M15.5 9a4 4 0 0 1 0 6"/><path d="M18.2 6.5a7.5 7.5 0 0 1 0 11"/>',
    "speaker_off": '<path d="M4 9.5h3.5L12 5.5v13L7.5 14.5H4z"/>'
                   '<path d="M16 9.5l5 5M21 9.5l-5 5"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "copy": '<rect x="7.5" y="7.5" width="12" height="13" rx="2.5"/>'
            '<path d="M15.5 4.5V4a1.5 1.5 0 0 0-1.5-1.5H6A2.5 2.5 0 0 0 3.5 5v10'
            'A1.5 1.5 0 0 0 5 16.5h.5"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "expand": '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
    "translate": '<path d="M3 5h9M7.5 3v2M5 5c.8 3.6 3.2 6.2 6.5 7.5"/>'
                 '<path d="M10.5 5c-.8 3.6-3.2 6.5-7 8"/>'
                 '<path d="M12.5 21l4-10 4 10M14 17.5h5"/>',
    "nav_translate": '<path d="M4 8h15M15 4l4 4-4 4"/><path d="M20 16H5M9 12l-4 4 4 4"/>',
    "download": '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5"/><path d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13'
                'a1.5 1.5 0 0 0 1.5-1.5V15"/>',
    "settings": '<circle cx="12" cy="12" r="3"/>'
                '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06'
                'a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09'
                'a1.65 1.65 0 0 0-1.08-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83'
                'l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09'
                'A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83'
                'l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09'
                'a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83'
                'l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09'
                'a1.65 1.65 0 0 0-1.51 1z"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><path d="M12 7.6v.01"/>',
    "folder": '<path d="M3.5 7A1.5 1.5 0 0 1 5 5.5h4l2 2h8A1.5 1.5 0 0 1 20.5 9v9'
              'A1.5 1.5 0 0 1 19 19.5H5A1.5 1.5 0 0 1 3.5 18z"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.6-4.5M4 4v3h3"/>'
               '<path d="M4 13a8 8 0 0 0 14.6 4.5M20 20v-3h-3"/>',
    "trash": '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5"/>',
    "chevron": '<path d="M6 9l6 6 6-6"/>',
}


def svg(name: str, color: str) -> str:
    body = _PATHS[name]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'{_STROKE.format(c=color)}>{body}</svg>'
    )


def _pixmap(name: str, color: str, size: int) -> QPixmap:
    app = QGuiApplication.instance()
    dpr = app.devicePixelRatio() if app else 1.0
    dpr = max(dpr, 1.0)
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.fill(Qt.transparent)
    renderer = QSvgRenderer(QByteArray(svg(name, color).encode("utf-8")))
    painter = QPainter(px)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, px.width(), px.height()))
    painter.end()
    px.setDevicePixelRatio(dpr)
    return px


@lru_cache(maxsize=256)
def icon(name: str, color: str = "#0B5BD3", size: int = 24, disabled_color: str = "#A3B1C6") -> QIcon:
    ic = QIcon()
    ic.addPixmap(_pixmap(name, color, size), QIcon.Normal, QIcon.Off)
    ic.addPixmap(_pixmap(name, color, size), QIcon.Active, QIcon.Off)
    ic.addPixmap(_pixmap(name, disabled_color, size), QIcon.Disabled, QIcon.Off)
    return ic


def icon_size(px: int) -> QSize:
    return QSize(px, px)
