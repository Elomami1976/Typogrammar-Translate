"""Shared fixtures.

Environment variables used by optional test groups:

* ``TYPOGRAMMAR_TEST_MODELS_DIR`` - a folder with installed Argos models used by
  real-inference integration and UI tests (marker ``models``).
* ``TYPOGRAMMAR_TEST_MODEL_CACHE`` - a folder with downloaded ``.argosmodel``
  files used by real install/remove tests.
* ``TYPOGRAMMAR_TEST_NETWORK=1`` - enables tests that download from the internet.
"""

from __future__ import annotations

import io
import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from typogrammar_translate.services.speech_service import SpeechBackend, Voice  # noqa: E402


def models_dir_or_skip() -> Path:
    d = os.environ.get("TYPOGRAMMAR_TEST_MODELS_DIR")
    if not d or not Path(d).is_dir():
        pytest.skip("TYPOGRAMMAR_TEST_MODELS_DIR not set: real model tests skipped")
    return Path(d)


def model_cache_or_skip() -> Path:
    d = os.environ.get("TYPOGRAMMAR_TEST_MODEL_CACHE")
    if not d or not Path(d).is_dir():
        pytest.skip("TYPOGRAMMAR_TEST_MODEL_CACHE not set: real install tests skipped")
    return Path(d)


@pytest.fixture
def data_dir(tmp_path, monkeypatch) -> Path:
    d = tmp_path / "appdata"
    d.mkdir()
    monkeypatch.setenv("TYPOGRAMMAR_DATA_DIR", str(d))
    return d


class FakeSpeechBackend(SpeechBackend):
    """In-memory speech backend; records what would be spoken."""

    def __init__(self, voices: list[Voice] | None = None, duration_checks: int = 3) -> None:
        self.available = True
        self._voices = voices if voices is not None else [
            Voice("tok-en", "Fake English", (0x409,), "onecore")
        ]
        self.spoken: list[tuple[str, str]] = []
        self.duration_checks = duration_checks
        self.stopped = 0

    def list_voices(self) -> list[Voice]:
        return list(self._voices)

    def speak(self, text, voice, is_cancelled):
        import time

        self.spoken.append((text, voice.token_id))
        for _ in range(self.duration_checks):
            if is_cancelled():
                self.stop()
                return
            time.sleep(0.02)

    def stop(self) -> None:
        self.stopped += 1


def make_package(
    path: Path,
    source: str = "en",
    target: str = "fr",
    version: str = "9.9",
    root: str | None = None,
    extra_members: dict[str, bytes] | None = None,
    metadata: dict | None = None,
    include_model: bool = True,
    include_tokenizer: bool = True,
) -> Path:
    """Build a synthetic .argosmodel archive (not a working neural model)."""
    root = root or f"translate-{source}_{target}-{version.replace('.', '_')}"
    meta = metadata if metadata is not None else {
        "package_version": version, "argos_version": "1.9", "from_code": source,
        "to_code": target, "from_name": source, "to_name": target, "type": "translate",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(f"{root}/metadata.json", json.dumps(meta))
        if include_model:
            zf.writestr(f"{root}/model/model.bin", b"\0" * 64)
            zf.writestr(f"{root}/model/config.json", "{}")
        if include_tokenizer:
            zf.writestr(f"{root}/sentencepiece.model", b"\0" * 16)
        zf.writestr(f"{root}/README.md", "test package")
        for name, data in (extra_members or {}).items():
            zf.writestr(name, data)
    path.write_bytes(buf.getvalue())
    return path


@pytest.fixture
def fake_speech_factory():
    def factory(voices=None):
        return lambda: FakeSpeechBackend(voices)

    return factory


def pytest_runtest_logreport(report):
    """On GitHub Actions, surface failures as annotations (visible without log access)."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not report.failed:
        return
    path, line, _ = report.location
    text = str(report.longrepr)[-1500:].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    sys.__stdout__.write(f"\n::error file={path},line={(line or 0) + 1},title={report.nodeid}::{text}\n")
    sys.__stdout__.flush()
