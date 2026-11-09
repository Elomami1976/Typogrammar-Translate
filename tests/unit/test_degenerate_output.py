from typogrammar_translate.core.translator import looks_degenerate


def test_detects_repeated_fragment():
    assert looks_degenerate("El tren sale a las 8:15.", "mainstre" * 60 + "@@")


def test_detects_repeated_word():
    assert looks_degenerate("El tren sale a las 8:15.", " ".join(["tiempo"] * 40))


def test_normal_translations_pass():
    assert not looks_degenerate("El tren sale a las 8:15.", "The train leaves at 8:15.")
    assert not looks_degenerate("Hola", "Hello")
    long_src = "Das ist ein Satz. " * 20
    assert not looks_degenerate(long_src, "This is a sentence. " * 20)
    # Short sources can legitimately produce longer outputs (e.g. Japanese -> English).
    assert not looks_degenerate("駅はどこですか？", "Excuse me, could you tell me where the station is?")
