"""Engine-level policy enforcement, independent of the UI."""

import pytest

from typogrammar_translate.core.exceptions import (
    EmptyInputError,
    InputTooLongError,
    ModelNotInstalledError,
    NonEnglishPairError,
    SameLanguageError,
    UnsupportedLanguageError,
)
from typogrammar_translate.core.model_manager import ModelManager
from typogrammar_translate.core.translator import TranslationEngine, discover_models

from ..conftest import make_package


@pytest.fixture
def engine(tmp_path):
    return TranslationEngine(tmp_path / "models", max_chars=100)


def test_missing_model(engine):
    with pytest.raises(ModelNotInstalledError) as ei:
        engine.translate("Hello", "en", "fr")
    assert "not installed" in str(ei.value)


def test_policy_checked_before_anything_else(engine):
    with pytest.raises(NonEnglishPairError):
        engine.translate("Bonjour", "fr", "de")
    with pytest.raises(SameLanguageError):
        engine.translate("Hello", "en", "en")
    with pytest.raises(UnsupportedLanguageError):
        engine.translate("Hello", "en", "zh")


def test_input_validation(engine):
    with pytest.raises(EmptyInputError):
        engine.validate_request("   \n ", "en", "fr")
    with pytest.raises(InputTooLongError) as ei:
        engine.validate_request("x" * 101, "en", "fr")
    assert ei.value.length == 101 and ei.value.limit == 100


def _install(tmp_path, engine, src, tgt):
    mgr = ModelManager(engine)
    mgr.ensure_dirs()
    return mgr.install_archive(make_package(tmp_path / f"{src}{tgt}.argosmodel", src, tgt),
                               allow_unpinned=True)


def test_no_pivot_through_english(tmp_path, engine):
    """With de->en and en->fr installed, de->fr must still be refused."""
    _install(tmp_path, engine, "de", "en")
    _install(tmp_path, engine, "en", "fr")
    assert engine.is_installed("de", "en") and engine.is_installed("en", "fr")
    with pytest.raises(NonEnglishPairError):
        engine.translate("Guten Tag", "de", "fr")


def test_prohibited_model_on_disk_is_ignored(tmp_path, engine):
    """A manually copied fr->de package is never discovered or used."""
    import zipfile

    pkg = make_package(tmp_path / "frde.argosmodel", "fr", "de")
    with zipfile.ZipFile(pkg) as zf:
        zf.extractall(engine.models_dir)
    assert discover_models(engine.models_dir) == {}
    engine.refresh()
    with pytest.raises(NonEnglishPairError):
        engine.translate("Bonjour", "fr", "de")


def test_reverse_direction_not_substituted(tmp_path, engine):
    _install(tmp_path, engine, "en", "ja")
    with pytest.raises(ModelNotInstalledError):
        engine.validate_request("こんにちは", "ja", "en")
