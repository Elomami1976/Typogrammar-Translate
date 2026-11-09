"""Exception hierarchy for TypoGrammar Translate."""

from __future__ import annotations


class TypoGrammarError(Exception):
    """Base class for all application errors with a user-presentable message."""


class TranslationPolicyError(TypoGrammarError):
    """A requested translation direction violates the English-only policy."""


class UnsupportedLanguageError(TranslationPolicyError):
    """A language code is not one of the ten approved languages."""


class SameLanguageError(TranslationPolicyError):
    """Source and target languages are identical."""


class NonEnglishPairError(TranslationPolicyError):
    """Neither endpoint is English (indirect routes are prohibited)."""


class ModelNotInstalledError(TypoGrammarError):
    """The direct model for a permitted direction is not installed."""

    def __init__(self, source: str, target: str) -> None:
        self.source = source
        self.target = target
        super().__init__(
            f"The {source} → {target} language model is not installed. "
            "Open Language Models to install it."
        )


class InputTooLongError(TypoGrammarError):
    """Input text exceeds the configured character limit."""

    def __init__(self, length: int, limit: int) -> None:
        self.length = length
        self.limit = limit
        super().__init__(
            f"The text is {length:,} characters long; the limit is {limit:,}. "
            "Shorten the text or raise the limit in Settings."
        )


class EmptyInputError(TypoGrammarError):
    """There is no text to translate."""


class TranslationFailedError(TypoGrammarError):
    """The translation engine raised an unexpected error."""


class ModelPackageError(TypoGrammarError):
    """A model package is invalid, unsafe, or failed to install."""


class ModelDownloadError(ModelPackageError):
    """A model package could not be downloaded."""


class OperationCancelledError(TypoGrammarError):
    """A long-running operation was cancelled by the user."""


class SpeechError(TypoGrammarError):
    """Speech synthesis is unavailable or failed."""
