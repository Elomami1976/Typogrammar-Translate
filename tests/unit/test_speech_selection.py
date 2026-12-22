import time

from typogrammar_translate.services.speech_service import (
    SpeechService,
    Voice,
    parse_lcids,
    select_voice,
)

from ..conftest import FakeSpeechBackend

EN_US = Voice("en-us", "Microsoft Zira", (0x409,), "onecore")
EN_GB = Voice("en-gb", "Microsoft Hazel", (0x809,), "sapi5")
AR_SA = Voice("ar-sa", "Microsoft Naayf", (0x401,), "onecore")
JA_JP = Voice("ja-jp", "Microsoft Haruka", (0x411,), "sapi5")
ZH_HK = Voice("zh-hk", "Microsoft Tracy", (0xC04,), "onecore")
ZH_TW = Voice("zh-tw", "Microsoft Hanhan", (0x404,), "onecore")
ZH_CN = Voice("zh-cn", "Microsoft Huihui", (0x804,), "sapi5")
# A voice whose *name* mentions French but whose metadata says German.
MISLEADING = Voice("de-de", "French-sounding Hedda", (0x407,), "sapi5")


def test_parse_lcids():
    assert parse_lcids("409") == (0x409,)
    assert parse_lcids("409;9") == (0x409, 0x9)
    assert parse_lcids("") == ()
    assert parse_lcids(None) == ()
    assert parse_lcids("zz;401") == (0x401,)


def test_matches_by_language_metadata():
    voices = [EN_US, AR_SA, JA_JP, MISLEADING]
    assert select_voice(voices, "ar") == AR_SA
    assert select_voice(voices, "ja") == JA_JP
    assert select_voice(voices, "de") == MISLEADING
    assert select_voice(voices, "fr") is None  # never matched by display name


def test_chinese_prefers_mainland_voice():
    # zh-CN wins even though the others are OneCore and sort earlier by name.
    assert select_voice([ZH_HK, ZH_TW, ZH_CN], "zh") == ZH_CN
    # Without a zh-CN voice any Chinese voice is still used.
    assert select_voice([ZH_TW, EN_US], "zh") == ZH_TW
    assert select_voice([ZH_CN], "ja") is None


def test_no_substitution_with_other_language():
    assert select_voice([EN_US, EN_GB], "ru") is None
    assert select_voice([], "en") is None


def test_regional_variants_match_primary_language():
    assert select_voice([EN_GB], "en") == EN_GB


def test_prefers_onecore_then_preferred_id():
    assert select_voice([EN_GB, EN_US], "en") == EN_US
    assert select_voice([EN_GB, EN_US], "en", preferred_id="en-gb") == EN_GB


def _service(voices):
    backend = FakeSpeechBackend(voices, duration_checks=20)
    svc = SpeechService(lambda: backend)
    svc.voices(timeout=2)
    return svc, backend


def test_service_speaks_with_matching_voice():
    svc, backend = _service([EN_US, AR_SA])
    finished = []
    svc.on_finished = finished.append
    assert svc.speak("مرحبا", "ar", "target")
    for _ in range(100):
        if finished:
            break
        time.sleep(0.02)
    assert backend.spoken == [("مرحبا", "ar-sa")]
    assert finished == ["target"]
    svc.shutdown()


def test_service_rejects_empty_text_and_missing_voice():
    svc, backend = _service([EN_US])
    assert not svc.speak("   ", "en")
    assert not svc.speak("Bonjour", "fr")
    assert not svc.has_voice("fr")
    assert svc.has_voice("en")
    time.sleep(0.1)
    assert backend.spoken == []
    svc.shutdown()


def test_toggle_stops_current_playback_and_repeated_clicks_are_safe():
    svc, backend = _service([EN_US])
    assert svc.toggle("one two three", "en", "source")
    for _ in range(50):
        if svc.speaking_tag == "source":
            break
        time.sleep(0.01)
    assert svc.speaking_tag == "source"
    assert svc.toggle("one two three", "en", "source") is False  # second click stops
    for _ in range(100):
        if svc.speaking_tag is None:
            break
        time.sleep(0.01)
    assert svc.speaking_tag is None
    for _ in range(10):  # rapid clicks never queue up a backlog
        svc.speak("hello", "en", "source")
    time.sleep(0.8)
    assert len(backend.spoken) <= 3
    svc.shutdown()


def test_unavailable_backend():
    class Unavailable(FakeSpeechBackend):
        def __init__(self):
            super().__init__([])
            self.available = False

    svc = SpeechService(Unavailable)
    svc.voices(timeout=2)
    assert not svc.available
    assert not svc.speak("hello", "en")
    svc.shutdown()
