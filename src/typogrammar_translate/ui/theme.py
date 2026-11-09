"""Light and dark themes (Qt style sheets) matching the TypoGrammar brand."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette

BRAND_NAVY = "#022756"
BRAND_YELLOW = "#FABE14"


@dataclass(frozen=True)
class Palette:
    name: str
    window: str
    header_from: str
    header_to: str
    card: str
    card_alt: str
    border: str
    text: str
    text_muted: str
    heading: str
    subtitle: str
    input_bg: str
    hover: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    danger: str
    success: str


LIGHT = Palette(
    name="light",
    window="#F3F6FC",
    header_from="#FFFFFF",
    header_to="#E4ECF9",
    card="#FFFFFF",
    card_alt="#EDF3FD",
    border="#D3DEEF",
    text="#0F1B33",
    text_muted="#5B6B85",
    heading="#0A1A3A",
    subtitle="#1F3A68",
    input_bg="#FFFFFF",
    hover="#E8EFFB",
    accent="#0B5BD3",
    accent_hover="#1468E6",
    accent_pressed="#0849AB",
    accent_soft="#E1EBFB",
    danger="#C62828",
    success="#1B7F3B",
)

DARK = Palette(
    name="dark",
    window="#0D1524",
    header_from="#14213A",
    header_to="#0F1A2E",
    card="#152238",
    card_alt="#1A2A45",
    border="#2A3B5A",
    text="#E7EDF7",
    text_muted="#9AA9C2",
    heading="#F2F6FC",
    subtitle="#A9C1EA",
    input_bg="#111C30",
    hover="#1F3152",
    accent="#2B74E8",
    accent_hover="#3D83F2",
    accent_pressed="#1F5FC7",
    accent_soft="#1E3254",
    danger="#EF6B6B",
    success="#56C27A",
)


def system_prefers_dark() -> bool:
    app = QGuiApplication.instance()
    if app is None:
        return False
    try:
        return app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:  # pragma: no cover - older Qt
        return app.palette().window().color().lightness() < 128


def resolve(theme: str) -> Palette:
    if theme == "dark":
        return DARK
    if theme == "light":
        return LIGHT
    return DARK if system_prefers_dark() else LIGHT


def qpalette(p: Palette) -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(p.window))
    pal.setColor(QPalette.WindowText, QColor(p.text))
    pal.setColor(QPalette.Base, QColor(p.input_bg))
    pal.setColor(QPalette.AlternateBase, QColor(p.card_alt))
    pal.setColor(QPalette.Text, QColor(p.text))
    pal.setColor(QPalette.Button, QColor(p.card))
    pal.setColor(QPalette.ButtonText, QColor(p.text))
    pal.setColor(QPalette.Highlight, QColor(p.accent))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ToolTipBase, QColor(p.card))
    pal.setColor(QPalette.ToolTipText, QColor(p.text))
    pal.setColor(QPalette.PlaceholderText, QColor(p.text_muted))
    pal.setColor(QPalette.Link, QColor("#8AB4F8" if p.name == "dark" else p.accent))
    return pal


def stylesheet(p: Palette, font_size: int) -> str:
    from ..resources import resource_path

    fs = font_size
    chevron = resource_path(f"icons/chevron_{p.name}.svg").as_posix()
    chevron_up = resource_path(f"icons/chevron_up_{p.name}.svg").as_posix()
    return f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI", "Yu Gothic UI", "Meiryo UI",
     "Segoe UI Symbol", sans-serif; }}
QWidget#Root {{ background: {p.window}; }}

/* ---------- Sidebar ---------- */
QFrame#Sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #06336F, stop:1 #021C42);
    border: none;
}}
QLabel#SidebarBrand {{ color: #FFFFFF; font-size: 19px; font-weight: 700; }}
QLabel#SidebarBrandAccent {{ color: {BRAND_YELLOW}; font-size: 22px; font-weight: 800; }}
QPushButton#NavButton {{
    color: #E6EEFA; background: transparent; border: none; border-radius: 12px;
    padding: 12px 16px; text-align: left; font-size: 15px; font-weight: 500;
}}
QPushButton#NavButton:hover {{ background: rgba(255,255,255,0.08); }}
QPushButton#NavButton:focus {{ outline: none; border: 1px solid rgba(255,255,255,0.45); }}
QPushButton#NavButton:checked {{
    color: #FFFFFF; font-weight: 600;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1466E0, stop:1 #0A4FC0);
}}

/* ---------- Content ---------- */
QFrame#ContentPanel {{
    background: {p.window};
    border-top-left-radius: 18px;
}}
QFrame#Header {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {p.header_from}, stop:1 {p.header_to});
    border: none; border-top-left-radius: 18px;
}}
QLabel#Title {{ color: {p.heading}; font-size: 30px; font-weight: 700; }}
QLabel#Subtitle {{ color: {p.subtitle}; font-size: 17px; }}
QLabel#VersionBadge {{
    color: {p.subtitle}; background: {p.accent_soft}; border-radius: 12px;
    padding: 6px 14px; font-size: 15px; font-weight: 500;
}}
QLabel#PageTitle {{ color: {p.heading}; font-size: 22px; font-weight: 700; }}
QLabel#SectionTitle {{ color: {p.heading}; font-size: 16px; font-weight: 600; }}
QLabel, QCheckBox, QRadioButton {{ color: {p.text}; font-size: 14px; }}
QLabel#Muted {{ color: {p.text_muted}; font-size: 13px; }}
QLabel#Counter {{ color: {p.text_muted}; font-size: 14px; }}
QLabel#Counter[over="true"] {{ color: {p.danger}; font-weight: 600; }}
QLabel#ErrorLabel {{ color: {p.danger}; font-size: 13px; }}
QLabel#StatusLabel {{ color: {p.text_muted}; font-size: 13px; }}

QFrame#Card {{
    background: {p.card}; border: 1px solid {p.border}; border-radius: 16px;
}}
QFrame#WorkArea {{
    background: {p.card_alt if p.name == "dark" else "rgba(255,255,255,0.65)"};
    border: 1px solid {p.border}; border-radius: 18px;
}}
QFrame#TextCard {{
    background: {p.input_bg}; border: 1px solid {p.border}; border-radius: 16px;
}}
QFrame#TextCard[focused="true"] {{ border: 1px solid {p.accent}; }}
QFrame#TextCard[role="target"] {{ background: {p.card_alt}; }}

QPlainTextEdit#TranslationText {{
    background: transparent; border: none; color: {p.text};
    font-size: {fs + 6}px; selection-background-color: {p.accent};
    selection-color: #FFFFFF;
}}
QPlainTextEdit, QTextBrowser {{
    background: {p.input_bg}; color: {p.text}; border: 1px solid {p.border};
    border-radius: 10px; padding: 6px;
}}

QComboBox#LangCombo {{
    background: {p.input_bg}; color: {p.text}; border: 1px solid {p.border};
    border-radius: 14px; padding: 8px 16px; font-size: 18px; font-weight: 600;
    min-height: 34px;
}}
QComboBox#LangCombo:hover {{ border-color: {p.accent}; }}
QComboBox#LangCombo:focus {{ border: 2px solid {p.accent}; }}
QComboBox#LangCombo::drop-down {{ border: none; width: 44px; }}
QComboBox#LangCombo::down-arrow {{ image: url("{chevron}"); width: 22px; height: 22px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 16px; height: 16px; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox:disabled {{ color: {p.text}; }}
QComboBox#LangCombo QAbstractItemView {{
    background: {p.card}; color: {p.text}; border: 1px solid {p.border};
    selection-background-color: {p.accent_soft}; selection-color: {p.text};
    font-size: 16px; padding: 4px; outline: none;
}}
QComboBox {{
    background: {p.input_bg}; color: {p.text}; border: 1px solid {p.border};
    border-radius: 8px; padding: 5px 10px; min-height: 22px;
}}
QComboBox QAbstractItemView {{ background: {p.card}; color: {p.text};
    selection-background-color: {p.accent_soft}; selection-color: {p.text}; }}
QSpinBox, QLineEdit {{
    background: {p.input_bg}; color: {p.text}; border: 1px solid {p.border};
    border-radius: 8px; padding: 5px 8px; min-height: 22px;
}}
QSpinBox:focus, QLineEdit:focus, QComboBox:focus {{ border: 1px solid {p.accent}; }}
QSpinBox {{ padding-right: 24px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border; width: 22px; border: none; background: transparent;
}}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {p.hover}; }}
QSpinBox::up-arrow {{ image: url("{chevron_up}"); width: 12px; height: 12px; }}
QSpinBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}

QToolButton#SwapButton {{
    background: {p.accent_soft}; border: 1px solid {p.border}; border-radius: 14px;
}}
QToolButton#SwapButton:hover {{ background: {p.hover}; border-color: {p.accent}; }}
QToolButton#SwapButton:focus {{ border: 2px solid {p.accent}; }}
QToolButton#IconButton {{
    background: transparent; border: none; border-radius: 8px; padding: 6px;
}}
QToolButton#IconButton:hover {{ background: {p.hover}; }}
QToolButton#IconButton:focus {{ border: 1px solid {p.accent}; }}
QToolButton#IconButton:checked {{ background: {p.accent_soft}; }}
QToolButton#IconButton:disabled {{ background: transparent; }}

QPushButton#PrimaryButton {{
    color: #FFFFFF; font-size: 19px; font-weight: 600; border: none; border-radius: 12px;
    padding: 12px 28px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0A4FC0, stop:1 {p.accent});
}}
QPushButton#PrimaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0D59D2, stop:1 {p.accent_hover});
}}
QPushButton#PrimaryButton:pressed {{ background: {p.accent_pressed}; }}
QPushButton#PrimaryButton:focus {{ border: 2px solid {BRAND_YELLOW}; }}
QPushButton#PrimaryButton:disabled {{ background: #7E9CCB; color: #EEF3FB; }}

QPushButton {{
    color: {p.text}; background: {p.card}; border: 1px solid {p.border};
    border-radius: 8px; padding: 7px 14px; font-size: 13px;
}}
QPushButton:hover {{ background: {p.hover}; border-color: {p.accent}; }}
QPushButton:focus {{ border: 1px solid {p.accent}; }}
QPushButton:disabled {{ color: {p.text_muted}; background: {p.window}; }}
QPushButton#AccentButton {{ color: #FFFFFF; background: {p.accent}; border: none; }}
QPushButton#AccentButton:hover {{ background: {p.accent_hover}; }}
QPushButton#AccentButton:disabled {{ background: #7E9CCB; }}
QPushButton#LinkButton {{
    color: {p.accent}; background: transparent; border: none; padding: 2px 4px;
    text-decoration: underline;
}}

QTableWidget {{
    background: {p.card}; color: {p.text}; border: 1px solid {p.border};
    border-radius: 10px; gridline-color: {p.border};
    selection-background-color: {p.accent_soft}; selection-color: {p.text};
    font-size: 13px;
}}
QHeaderView::section {{
    background: {p.card_alt}; color: {p.text}; border: none;
    border-bottom: 1px solid {p.border}; padding: 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: {p.card_alt}; border: none; }}
QProgressBar {{
    background: {p.accent_soft}; border: none; border-radius: 5px; height: 10px;
    text-align: center; color: {p.text}; font-size: 11px;
}}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 5px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {p.card}; color: {p.text}; border: 1px solid {p.border};
    padding: 6px; font-size: 13px; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 16px; height: 16px; }}
QDialog {{ background: {p.window}; }}
"""
