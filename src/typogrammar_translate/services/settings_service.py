"""Persistent application settings stored as JSON in the user's profile.

Mutable data never lives next to the executable (which may be inside
Program Files). The settings file is written atomically and a corrupted file
is backed up and replaced with defaults instead of crashing the application.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from ..core import language_policy as policy
from ..core.exceptions import TranslationPolicyError

log = logging.getLogger(__name__)

APP_VENDOR = "TypoGrammar"
APP_DIR_NAME = "Translate"

THEMES = ("system", "light", "dark")
MIN_FONT, MAX_FONT, DEFAULT_FONT = 10, 28, 15
MIN_CHARS, MAX_CHARS_LIMIT, DEFAULT_MAX_CHARS = 100, 50_000, 5_000


def user_data_dir() -> Path:
    """%LOCALAPPDATA%\\TypoGrammar\\Translate (overridable for tests)."""
    override = os.environ.get("TYPOGRAMMAR_DATA_DIR")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_VENDOR / APP_DIR_NAME


def default_models_dir() -> Path:
    return user_data_dir() / "models"


@dataclass
class Settings:
    theme: str = "system"
    default_source: str = "en"
    default_target: str = "ar"
    font_size: int = DEFAULT_FONT
    max_chars: int = DEFAULT_MAX_CHARS
    models_dir: str = ""  # empty -> default_models_dir()
    check_updates: bool = False
    window_geometry: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def effective_models_dir(self) -> Path:
        if self.models_dir:
            return Path(self.models_dir)
        return default_models_dir()

    def sanitized(self) -> Settings:
        """Return a copy with every field coerced into a valid range."""
        s = Settings(**asdict(self))
        if s.theme not in THEMES:
            s.theme = "system"
        try:
            s.default_source, s.default_target = policy.validate_direction(
                s.default_source, s.default_target
            )
        except TranslationPolicyError:
            s.default_source, s.default_target = "en", "ar"
        s.font_size = _clamp_int(s.font_size, MIN_FONT, MAX_FONT, DEFAULT_FONT)
        s.max_chars = _clamp_int(s.max_chars, MIN_CHARS, MAX_CHARS_LIMIT, DEFAULT_MAX_CHARS)
        if not isinstance(s.models_dir, str):
            s.models_dir = ""
        if s.models_dir and not _is_safe_models_dir(Path(s.models_dir)):
            s.models_dir = ""
        s.check_updates = bool(s.check_updates) if isinstance(s.check_updates, bool) else False
        if not isinstance(s.window_geometry, str):
            s.window_geometry = ""
        if not isinstance(s.extra, dict):
            s.extra = {}
        return s


def _clamp_int(value: Any, lo: int, hi: int, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return max(lo, min(hi, int(value)))


def _is_safe_models_dir(path: Path) -> bool:
    """Reject relative paths and protected install locations."""
    if not path.is_absolute():
        return False
    lowered = str(path).lower()
    for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "SystemRoot", "windir"):
        root = os.environ.get(env)
        if root and lowered.startswith(root.lower().rstrip("\\") + "\\"):
            return False
        if root and lowered == root.lower().rstrip("\\"):
            return False
    return True


def is_safe_models_dir(path: Path) -> bool:
    return _is_safe_models_dir(path)


class SettingsService:
    FILE_NAME = "settings.json"

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = Path(directory) if directory else user_data_dir()
        self.path = self.directory / self.FILE_NAME
        self.settings = self.load()

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("settings root is not an object")
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            log.warning("Settings file unreadable (%s); using defaults.", exc)
            self._backup_corrupt()
            return Settings()
        known = {f.name for f in fields(Settings)}
        data = {k: v for k, v in raw.items() if k in known}
        try:
            return Settings(**data).sanitized()
        except TypeError:
            return Settings()

    def _backup_corrupt(self) -> None:
        try:
            self.path.replace(self.path.with_suffix(".json.corrupt"))
        except OSError:
            pass

    def save(self) -> None:
        self.settings = self.settings.sanitized()
        self.directory.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(self.settings), indent=2, ensure_ascii=False)
        fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self.path)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def update(self, **changes: Any) -> Settings:
        for key, value in changes.items():
            if not hasattr(self.settings, key):
                raise AttributeError(key)
            setattr(self.settings, key, value)
        self.save()
        return self.settings
