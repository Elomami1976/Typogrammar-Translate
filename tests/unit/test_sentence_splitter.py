from typogrammar_translate.core.sentence_splitter import MAX_SENTENCE_CHARS, split_sentences


def test_basic_english():
    assert split_sentences("Hello there. How are you? I'm fine!") == [
        "Hello there.", "How are you?", "I'm fine!"]


def test_abbreviations_and_numbers_do_not_split():
    text = "Dr. Smith paid $3.50 for it, e.g. at 10 a.m. on Monday. Then he left."
    assert split_sentences(text) == [
        "Dr. Smith paid $3.50 for it, e.g. at 10 a.m. on Monday.", "Then he left."]


def test_lowercase_continuation_not_split():
    assert split_sentences("Version 2.0 is out. it works.") == ["Version 2.0 is out. it works."]


def test_japanese():
    assert split_sentences("今日はいい天気ですね。駅はどこですか？はい！") == [
        "今日はいい天気ですね。", "駅はどこですか？", "はい！"]


def test_chinese():
    assert split_sentences("今天天气很好。火车站在哪里？太好了！") == [
        "今天天气很好。", "火车站在哪里？", "太好了！"]
    assert split_sentences("他说：“走吧。”然后离开了。") == ["他说：“走吧。”", "然后离开了。"]


def test_long_chinese_sentence_splits_at_fullwidth_comma():
    text = "，".join(["我们今天去公园散步"] * 60)
    parts = split_sentences(text)
    assert len(parts) > 1
    assert all(len(p) <= MAX_SENTENCE_CHARS for p in parts)
    assert all(p.endswith("，") for p in parts[:-1])
    assert "".join(parts) == text


def test_arabic_question_mark():
    assert split_sentences("كيف حالك؟ أنا بخير.") == ["كيف حالك؟", "أنا بخير."]


def test_quotes_stay_attached():
    assert split_sentences('He said "Stop." Then silence.') == ['He said "Stop."', "Then silence."]


def test_empty_and_whitespace():
    assert split_sentences("") == []
    assert split_sentences("   ") == []


def test_long_sentence_split_without_loss():
    text = ", ".join(["word"] * 400)
    parts = split_sentences(text)
    assert len(parts) > 1
    assert all(len(p) <= MAX_SENTENCE_CHARS for p in parts)
    assert "".join(parts).replace(",", "").replace(" ", "") == text.replace(",", "").replace(" ", "")
