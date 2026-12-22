"""Windows Speech API integration (runs only on Windows with SAPI)."""

from __future__ import annotations

import sys

import pytest

from typogrammar_translate.services.speech_service import SapiBackend, SpeechService, select_voice

pytestmark = [
    pytest.mark.windows,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows only"),
]


@pytest.fixture(scope="module")
def backend():
    b = SapiBackend()
    if not b.available:
        pytest.skip("pywin32 / SAPI unavailable")
    yield b
    b.close()


def test_enumerates_voices_with_language_metadata(backend):
    voices = backend.list_voices()
    if not voices:
        pytest.skip("no Windows voices installed")
    assert all(v.token_id and v.name for v in voices)
    assert any(v.lcids for v in voices)


def test_synthesizes_audio_for_each_available_language(backend):
    voices = backend.list_voices()
    samples = {"en": "Hello world.", "ar": "مرحبا بالعالم.", "fr": "Bonjour.", "de": "Hallo Welt.",
               "es": "Hola mundo.", "it": "Ciao mondo.", "pt": "Olá mundo.", "ru": "Привет мир.",
               "id": "Halo dunia.", "ja": "こんにちは世界。", "zh": "你好，世界。"}
    synthesized = 0
    for code, text in samples.items():
        voice = select_voice(voices, code)
        if voice is None:
            continue
        assert backend.synthesize_to_bytes(text, voice) > 1000, code
        synthesized += 1
    if synthesized == 0:
        pytest.skip("no voices for supported languages")


def test_xml_markup_is_spoken_as_text_not_interpreted(backend):
    voices = backend.list_voices()
    voice = select_voice(voices, "en")
    if voice is None:
        pytest.skip("no English voice")
    # With SVSFIsNotXML this must not raise or change voices.
    assert backend.synthesize_to_bytes('<voice required="Gender=Female">x</voice>', voice) > 0


def test_service_starts_and_shuts_down_cleanly():
    svc = SpeechService()
    svc.voices(timeout=10)
    svc.shutdown(timeout=5)
