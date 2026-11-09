"""Install, use and remove real model packages (checksum-verified)."""

from __future__ import annotations

import os

import pytest

from typogrammar_translate.core import model_registry as registry
from typogrammar_translate.core.model_manager import ModelManager, inspect_archive
from typogrammar_translate.core.translator import TranslationEngine, discover_models

from ..conftest import model_cache_or_skip, models_dir_or_skip


def _cached(cache, src, tgt):
    pinned = registry.pinned_for(src, tgt)
    path = cache / pinned.url.rsplit("/", 1)[-1]
    if not path.exists():
        pytest.skip(f"{path.name} not in model cache")
    return path


@pytest.mark.models
def test_cached_archives_match_pinned_checksums():
    cache = model_cache_or_skip()
    checked = 0
    for pinned in registry.PINNED_MODELS:
        path = cache / pinned.url.rsplit("/", 1)[-1]
        if not path.exists():
            continue
        info = inspect_archive(path)
        assert info.pinned == pinned
        assert (info.source, info.target, info.version) == (pinned.source, pinned.target, pinned.version)
        checked += 1
    assert checked > 0


@pytest.mark.models
def test_install_translate_remove_real_model(tmp_path):
    cache = model_cache_or_skip()
    archive = _cached(cache, "en", "fr")
    engine = TranslationEngine(tmp_path / "models")
    mgr = ModelManager(engine)
    model = mgr.install_archive(archive)
    assert model.verified and model.version == "1.9"
    out = engine.translate("The weather is nice today.", "en", "fr")
    assert out.strip()
    assert any(w in out.lower() for w in ("temps", "beau", "météo", "aujourd"))
    mgr.remove("en", "fr")
    assert not engine.is_installed("en", "fr")
    assert discover_models(tmp_path / "models") == {}
    engine.close()


@pytest.mark.models
def test_installed_models_discovered():
    d = models_dir_or_skip()
    found = discover_models(d)
    assert found, "no models discovered"
    for (src, tgt), m in found.items():
        assert (src, tgt) in registry.PINNED_BY_DIRECTION
        assert m.version


@pytest.mark.network
@pytest.mark.skipif(os.environ.get("TYPOGRAMMAR_TEST_NETWORK") != "1",
                    reason="set TYPOGRAMMAR_TEST_NETWORK=1 to run download tests")
def test_download_and_install_from_argos(tmp_path):
    engine = TranslationEngine(tmp_path / "models")
    mgr = ModelManager(engine)
    assert mgr.refresh_index() == 18
    progress = []
    model = mgr.download_and_install("en", "fr", progress=lambda d, t: progress.append((d, t)))
    assert model.verified
    assert progress and progress[-1][0] == progress[-1][1]
    assert engine.translate("Good night.", "en", "fr").strip()
    engine.close()
