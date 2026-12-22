"""Real neural translation with installed Argos models (no mocks).

Requires TYPOGRAMMAR_TEST_MODELS_DIR pointing at a folder with installed models.
"""

from __future__ import annotations

import re
import socket

import pytest

from typogrammar_translate.core import language_policy as policy
from typogrammar_translate.core.exceptions import OperationCancelledError
from typogrammar_translate.core.translator import TranslationEngine

from ..conftest import models_dir_or_skip

pytestmark = pytest.mark.models

SAMPLES = {
    "en": "Learning a new language opens doors to new opportunities. The meeting starts at 3:30 p.m.",
    "ar": "تعلم لغة جديدة يفتح أبوابا للفرص الجديدة. الاجتماع يبدأ غدا.",
    "fr": "Bonjour, comment allez-vous ? Il fait beau aujourd'hui.",
    "es": "El tren sale a las 8:15. ¿Quieres venir conmigo?",
    "pt": "Eu gosto de ler livros. O preço é 12,50 euros.",
    "de": "Das Wetter ist heute schön. Ich habe 3 Katzen.",
    "it": "Dove si trova la stazione? Grazie mille.",
    "ru": "Привет! Как дела? Сегодня 25 градусов.",
    "id": "Saya suka makan nasi goreng. Berapa harganya?",
    "ja": "今日はいい天気ですね。駅はどこですか？",
    "zh": "今天天气很好。火车站在哪里？",
}

SCRIPT = {
    "ar": re.compile(r"[؀-ۿ]"),
    "ru": re.compile(r"[Ѐ-ӿ]"),
    "ja": re.compile(r"[぀-ヿ一-鿿]"),
    "zh": re.compile(r"[一-鿿]"),
}


@pytest.fixture(scope="module")
def engine():
    eng = TranslationEngine(models_dir_or_skip(), max_chars=50_000)
    yield eng
    eng.close()


def _require(engine, src, tgt):
    if not engine.is_installed(src, tgt):
        pytest.skip(f"{src}->{tgt} model not installed")


def _looks_valid(text: str, tgt: str) -> None:
    assert text.strip(), "empty translation"
    assert "�" not in text, "replacement characters in output"
    assert "▁" not in text, "untokenized SentencePiece markers"
    if tgt in SCRIPT:
        assert SCRIPT[tgt].search(text), f"output not in expected script: {text!r}"
    if tgt == "en":
        letters = [c for c in text if c.isalpha()]
        assert letters and sum(c.isascii() for c in letters) / len(letters) > 0.9, text


@pytest.mark.parametrize("src,tgt", sorted(policy.PERMITTED_DIRECTIONS))
def test_direction_translates(engine, src, tgt):
    _require(engine, src, tgt)
    out = engine.translate(SAMPLES[src], src, tgt)
    _looks_valid(out, tgt)
    assert out.strip() != SAMPLES[src].strip()


def test_numbers_and_punctuation_preserved(engine):
    _require(engine, "de", "en")
    out = engine.translate("Ich habe 3 Katzen und 12 Hunde.", "de", "en")
    assert "3" in out or "three" in out.lower()
    assert "12" in out or "twelve" in out.lower()
    assert out.rstrip().endswith(".")


def test_clock_time_not_split(engine):
    _require(engine, "es", "en")
    out = engine.translate("El tren sale a las 8:15.", "es", "en")
    assert "8:15" in out


def test_multiline_paragraphs_preserved(engine):
    _require(engine, "en", "fr")
    text = "First paragraph here.\n\nSecond paragraph. It has two sentences.\nThird line."
    out = engine.translate(text, "en", "fr")
    assert out.count("\n") == text.count("\n")
    lines = out.split("\n")
    assert lines[1] == ""
    assert all(lines[i].strip() for i in (0, 2, 3))


def test_long_text(engine):
    _require(engine, "en", "fr")
    para = ("The quick brown fox jumps over the lazy dog. Machine translation runs entirely "
            "on this computer, so no text leaves the device. ")
    text = para * 25  # ~3,900 characters
    out = engine.translate(text, "en", "fr")
    _looks_valid(out, "fr")
    assert len(out) > len(text) * 0.6


def test_arabic_unicode_roundtrip(engine):
    _require(engine, "en", "ar")
    _require(engine, "ar", "en")
    ar = engine.translate("Good morning, my friend.", "en", "ar")
    _looks_valid(ar, "ar")
    back = engine.translate(ar, "ar", "en")
    _looks_valid(back, "en")


def test_japanese_unicode(engine):
    _require(engine, "en", "ja")
    out = engine.translate("Where is the train station?", "en", "ja")
    _looks_valid(out, "ja")
    assert " " not in out.strip() or len(out) > 20


def test_chinese_simplified(engine):
    _require(engine, "en", "zh")
    _require(engine, "zh", "en")
    out = engine.translate("Where is the train station? I would like a cup of tea.", "en", "zh")
    _looks_valid(out, "zh")
    assert "。 " not in out and "？ " not in out, f"sentences joined with spaces: {out!r}"
    back = engine.translate("今天天气很好。我喜欢喝茶。", "zh", "en")
    _looks_valid(back, "en")
    assert len(back.split()) >= 4


def test_unusual_unicode_input_is_safe(engine):
    _require(engine, "en", "fr")
    out = engine.translate("Hello 👋 world ​‮ test \U0001F600.", "en", "fr")
    assert isinstance(out, str) and out.strip()


def test_cancellation(engine):
    _require(engine, "en", "fr")
    with pytest.raises(OperationCancelledError):
        engine.translate("Hello there.\n" * 50, "en", "fr", is_cancelled=lambda: True)
    # Engine still usable afterwards (error recovery).
    assert engine.translate("Hello.", "en", "fr").strip()


def test_offline_translation(engine, monkeypatch):
    """Translation must not touch the network."""
    _require(engine, "en", "de")

    def no_network(*_a, **_k):
        raise AssertionError("network access attempted during translation")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    engine.unload_all()  # force a fresh model load while offline
    out = engine.translate("The house is small.", "en", "de")
    _looks_valid(out, "de")


def test_recovers_from_degenerate_precision(engine):
    """Real int16 garbage (where the CPU supports int16) is retried in float32."""
    import ctranslate2

    from typogrammar_translate.core import translator as tr

    _require(engine, "es", "en")
    if "int16" not in ctranslate2.get_supported_compute_types("cpu"):
        pytest.skip("CPU has no int16 support")
    model = engine.installed_models()[("es", "en")]
    with engine.exclusive():
        engine.unload_all()
        engine._loaded[("es", "en")] = tr._LoadedModel(model, compute_type="int16")
    out = engine.translate("El tren sale a las 8:15.\nGracias.", "es", "en")
    assert "8:15" in out
    assert engine._loaded[("es", "en")].compute_type == "float32"
    engine.unload_all()


def test_degenerate_output_triggers_float32_retry(engine, monkeypatch):
    """Simulated garbage from the first attempt (any CPU); the real float32 retry must succeed."""
    from typogrammar_translate.core import translator as tr

    _require(engine, "es", "en")
    real_run = tr.TranslationEngine._run_batch

    def garbage_unless_float32(lm, batch, prefix):
        if lm.compute_type != "float32":
            return ["mainstre" * 60 for _ in batch]
        return real_run(lm, batch, prefix)

    monkeypatch.setattr(tr.TranslationEngine, "_run_batch", staticmethod(garbage_unless_float32))
    engine.unload_all()
    out = engine.translate("El tren sale a las 8:15.", "es", "en")
    assert "8:15" in out and "mainstre" not in out
    assert engine._loaded[("es", "en")].compute_type == "float32"
    engine.unload_all()
