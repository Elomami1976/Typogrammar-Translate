import itertools

import pytest

from typogrammar_translate.core import language_policy as policy
from typogrammar_translate.core.exceptions import (
    NonEnglishPairError,
    SameLanguageError,
    TranslationPolicyError,
    UnsupportedLanguageError,
)

APPROVED = ["en", "ar", "fr", "es", "pt", "de", "it", "ru", "id", "ja", "zh"]
EXPECTED_DIRECTIONS = sorted(
    [("en", c) for c in APPROVED[1:]] + [(c, "en") for c in APPROVED[1:]]
)


def test_exactly_eleven_languages():
    assert list(policy.SUPPORTED_CODES) == APPROVED


def test_exactly_twenty_directions():
    assert sorted(policy.PERMITTED_DIRECTIONS) == EXPECTED_DIRECTIONS
    assert len(policy.PERMITTED_DIRECTIONS) == 20


@pytest.mark.parametrize("src,tgt", EXPECTED_DIRECTIONS)
def test_every_permitted_direction_validates(src, tgt):
    assert policy.validate_direction(src, tgt) == (src, tgt)
    assert policy.is_permitted(src, tgt)


NON_ENGLISH_PAIRS = [
    (a, b) for a, b in itertools.permutations(APPROVED[1:], 2)
]


@pytest.mark.parametrize("src,tgt", NON_ENGLISH_PAIRS)
def test_all_non_english_pairs_rejected(src, tgt):
    with pytest.raises(NonEnglishPairError):
        policy.validate_direction(src, tgt)
    assert not policy.is_permitted(src, tgt)


@pytest.mark.parametrize("src,tgt", [("ar", "fr"), ("fr", "de"), ("es", "ru"), ("ja", "ar"), ("pt", "it"), ("zh", "ja")])
def test_prohibited_examples_from_specification(src, tgt):
    with pytest.raises(TranslationPolicyError):
        policy.validate_direction(src, tgt)


@pytest.mark.parametrize("code", APPROVED)
def test_identical_languages_rejected(code):
    with pytest.raises(SameLanguageError):
        policy.validate_direction(code, code)


@pytest.mark.parametrize("bad", ["zt", "zh-TW", "xx", "", "english", None, 5, "en-US", "../en"])
def test_unsupported_codes_rejected(bad):
    with pytest.raises(UnsupportedLanguageError):
        policy.validate_direction(bad, "en")
    with pytest.raises(UnsupportedLanguageError):
        policy.validate_direction("en", bad)


def test_codes_are_normalized():
    assert policy.validate_direction(" EN ", "Ja") == ("en", "ja")
    assert policy.validate_direction("ZH", "en") == ("zh", "en")


def test_allowed_targets():
    assert policy.allowed_targets("en") == APPROVED[1:]
    for code in APPROVED[1:]:
        assert policy.allowed_targets(code) == ["en"]


@pytest.mark.parametrize("src", APPROVED[1:])
def test_coerce_non_english_source_forces_english_target(src):
    for tgt in APPROVED:
        assert policy.coerce_pair(src, tgt) == (src, "en")


def test_coerce_english_source_keeps_valid_target():
    assert policy.coerce_pair("en", "ja") == ("en", "ja")
    assert policy.coerce_pair("en", "en") == ("en", "ar")
    assert policy.coerce_pair("en", "zz") == ("en", "ar")


def test_every_coerced_pair_is_permitted():
    for src, tgt in itertools.product(APPROVED, APPROVED + ["zz"]):
        assert policy.is_permitted(*policy.coerce_pair(src, tgt))


def test_rtl_only_arabic():
    assert policy.is_rtl("ar")
    assert not any(policy.is_rtl(c) for c in APPROVED if c != "ar")
