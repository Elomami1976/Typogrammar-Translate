"""Centralized English-only translation policy.

Every translation request, regardless of where it originates, must pass
through :func:`validate_direction`. The UI restricts choices for convenience,
but this module is the single authority that the engine enforces.
"""

from __future__ import annotations

from dataclasses import dataclass

from .exceptions import (
    NonEnglishPairError,
    SameLanguageError,
    UnsupportedLanguageError,
)

ENGLISH = "en"


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    native_name: str
    rtl: bool = False
    # BCP-47 / Windows locale prefixes used for voice matching.
    locale_prefix: str = ""
    # Windows LCID primary language id (low 10 bits of the LCID).
    primary_lang_id: int = 0
    # Full LCIDs of the preferred regional variant, used to rank voices when
    # several regions share the primary language (e.g. zh-CN over zh-HK).
    preferred_lcids: tuple[int, ...] = ()


LANGUAGES: dict[str, Language] = {
    lang.code: lang
    for lang in (
        Language("en", "English", "English", locale_prefix="en", primary_lang_id=0x09),
        Language("ar", "Arabic", "العربية", rtl=True,
                 locale_prefix="ar", primary_lang_id=0x01),
        Language("fr", "French", "Français", locale_prefix="fr", primary_lang_id=0x0C),
        Language("es", "Spanish", "Español", locale_prefix="es", primary_lang_id=0x0A),
        Language("pt", "Portuguese", "Português", locale_prefix="pt", primary_lang_id=0x16),
        Language("de", "German", "Deutsch", locale_prefix="de", primary_lang_id=0x07),
        Language("it", "Italian", "Italiano", locale_prefix="it", primary_lang_id=0x10),
        Language("ru", "Russian", "Русский",
                 locale_prefix="ru", primary_lang_id=0x19),
        Language("id", "Indonesian", "Bahasa Indonesia", locale_prefix="id", primary_lang_id=0x21),
        Language("ja", "Japanese", "日本語", locale_prefix="ja", primary_lang_id=0x11),
        Language("zh", "Chinese (Simplified)", "简体中文", locale_prefix="zh", primary_lang_id=0x04,
                 preferred_lcids=(0x804, 0x1004)),
    )
}

# Languages written without spaces between sentences.
NO_SPACE_LANGUAGES: frozenset[str] = frozenset({"ja", "zh"})

SUPPORTED_CODES: tuple[str, ...] = tuple(LANGUAGES)
NON_ENGLISH_CODES: tuple[str, ...] = tuple(c for c in SUPPORTED_CODES if c != ENGLISH)


def permitted_directions() -> list[tuple[str, str]]:
    """Return all permitted (source, target) directions (to/from English)."""
    out: list[tuple[str, str]] = []
    for code in NON_ENGLISH_CODES:
        out.append((ENGLISH, code))
        out.append((code, ENGLISH))
    return out


PERMITTED_DIRECTIONS: frozenset[tuple[str, str]] = frozenset(permitted_directions())


def normalize_code(code: object) -> str:
    if not isinstance(code, str):
        raise UnsupportedLanguageError(f"Invalid language code: {code!r}")
    return code.strip().lower()


def validate_language(code: object) -> str:
    norm = normalize_code(code)
    if norm not in LANGUAGES:
        raise UnsupportedLanguageError(f"Unsupported language: {code!r}")
    return norm


def validate_direction(source: object, target: object) -> tuple[str, str]:
    """Validate a translation direction and return normalized codes.

    Raises a :class:`TranslationPolicyError` subclass when the request is not
    one of the approved direct directions.
    """
    src = validate_language(source)
    tgt = validate_language(target)
    if src == tgt:
        raise SameLanguageError("Source and target languages must be different.")
    if ENGLISH not in (src, tgt):
        raise NonEnglishPairError(
            f"Translation from {LANGUAGES[src].name} to {LANGUAGES[tgt].name} is not "
            "supported. TypoGrammar Translate only translates to or from English."
        )
    # Defensive: by construction the above implies membership.
    if (src, tgt) not in PERMITTED_DIRECTIONS:  # pragma: no cover
        raise NonEnglishPairError(f"Direction {src}->{tgt} is not permitted.")
    return src, tgt


def is_permitted(source: object, target: object) -> bool:
    try:
        validate_direction(source, target)
    except Exception:
        return False
    return True


def allowed_targets(source: str) -> list[str]:
    """Targets the UI may offer for a given source."""
    src = validate_language(source)
    if src == ENGLISH:
        return list(NON_ENGLISH_CODES)
    return [ENGLISH]


def coerce_pair(source: str, target: str) -> tuple[str, str]:
    """Return the closest legal pair after the user changes the source.

    * Non-English source -> target becomes English.
    * English source with an invalid target -> keep target if non-English,
      otherwise pick the first non-English language.
    """
    src = validate_language(source)
    try:
        tgt = validate_language(target)
    except UnsupportedLanguageError:
        tgt = ENGLISH if src != ENGLISH else NON_ENGLISH_CODES[0]
    if src != ENGLISH:
        return src, ENGLISH
    if tgt == ENGLISH:
        tgt = NON_ENGLISH_CODES[0]
    return src, tgt


def language_name(code: str) -> str:
    lang = LANGUAGES.get(code)
    return lang.name if lang else code


def is_rtl(code: str) -> bool:
    lang = LANGUAGES.get(code)
    return bool(lang and lang.rtl)
