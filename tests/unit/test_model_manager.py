"""Model package validation, installation and removal (synthetic packages).

These packages contain placeholder files, not neural models: they exercise
the package-handling code only. Real inference is covered by
tests/integration.
"""

import hashlib
import io
import zipfile

import pytest

from typogrammar_translate.core import model_manager as mm
from typogrammar_translate.core import model_registry as registry
from typogrammar_translate.core.exceptions import (
    ModelDownloadError,
    ModelPackageError,
    OperationCancelledError,
)
from typogrammar_translate.core.translator import TranslationEngine

from ..conftest import make_package


@pytest.fixture
def manager(tmp_path):
    engine = TranslationEngine(tmp_path / "models")
    m = mm.ModelManager(engine)
    m.ensure_dirs()
    return m


def test_inspect_valid_package(tmp_path):
    info = mm.inspect_archive(make_package(tmp_path / "p.argosmodel", "en", "ja", "1.1"))
    assert (info.source, info.target, info.version) == ("en", "ja", "1.1")
    assert info.pinned is None
    assert len(info.sha256) == 64


@pytest.mark.parametrize("member", ["../evil.txt", "/abs/evil.txt", "C:/evil.txt", "a\\..\\evil.txt"])
def test_path_traversal_rejected(tmp_path, member):
    pkg = tmp_path / "p.argosmodel"
    make_package(pkg, root="translate-en_fr", extra_members={})
    data = io.BytesIO(pkg.read_bytes())
    with zipfile.ZipFile(data, "a") as zf:
        zf.writestr(member, "x")
    pkg.write_bytes(data.getvalue())
    with pytest.raises(ModelPackageError):
        mm.inspect_archive(pkg)


def test_symlink_member_rejected(tmp_path):
    pkg = make_package(tmp_path / "p.argosmodel", root="translate-en_fr")
    data = io.BytesIO(pkg.read_bytes())
    with zipfile.ZipFile(data, "a") as zf:
        info = zipfile.ZipInfo("translate-en_fr/link")
        info.external_attr = (0o120777 << 16)
        zf.writestr(info, "/etc/passwd")
    pkg.write_bytes(data.getvalue())
    with pytest.raises(ModelPackageError, match="link"):
        mm.inspect_archive(pkg)


def test_two_roots_rejected(tmp_path):
    pkg = make_package(tmp_path / "p.argosmodel", root="a", extra_members={"b/x.txt": b"x"})
    with pytest.raises(ModelPackageError, match="one top-level"):
        mm.inspect_archive(pkg)


@pytest.mark.parametrize("src,tgt", [("fr", "de"), ("ar", "fr"), ("en", "zt"), ("zh", "ja"), ("en", "en")])
def test_prohibited_direction_package_rejected(tmp_path, src, tgt):
    pkg = make_package(tmp_path / "p.argosmodel", src, tgt)
    with pytest.raises(ModelPackageError, match="not one of the supported"):
        mm.inspect_archive(pkg)


def test_missing_parts_rejected(tmp_path):
    with pytest.raises(ModelPackageError, match="model.bin"):
        mm.inspect_archive(make_package(tmp_path / "a.argosmodel", include_model=False))
    with pytest.raises(ModelPackageError, match="tokenizer"):
        mm.inspect_archive(make_package(tmp_path / "b.argosmodel", include_tokenizer=False))
    with pytest.raises(ModelPackageError, match="JSON"):
        mm.inspect_archive(_bad_meta(tmp_path))


def _bad_meta(tmp_path):
    p = tmp_path / "bad.argosmodel"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("r/metadata.json", "{oops")
        zf.writestr("r/model/model.bin", b"0")
        zf.writestr("r/sentencepiece.model", b"0")
    p.write_bytes(buf.getvalue())
    return p


def test_not_a_zip(tmp_path):
    p = tmp_path / "x.argosmodel"
    p.write_bytes(b"MZ\x90\x00 definitely not a zip")
    with pytest.raises(ModelPackageError, match="not a valid"):
        mm.inspect_archive(p)


def test_unpinned_install_requires_explicit_permission(manager, tmp_path):
    pkg = make_package(tmp_path / "p.argosmodel", "en", "fr")
    with pytest.raises(ModelPackageError, match="verified"):
        manager.install_archive(pkg)
    assert manager.engine.installed_models() == {}


def test_install_remove_and_replace(manager, tmp_path):
    pkg = make_package(tmp_path / "p.argosmodel", "en", "fr", "1.0")
    model = manager.install_archive(pkg, allow_unpinned=True)
    assert model.direction == ("en", "fr")
    assert model.path.name == "translate-en_fr"
    assert not model.verified
    assert manager.engine.is_installed("en", "fr")

    newer = make_package(tmp_path / "q.argosmodel", "en", "fr", "2.0")
    model2 = manager.install_archive(newer, allow_unpinned=True)
    assert model2.version == "2.0"
    dirs = [p.name for p in manager.models_dir.iterdir() if not p.name.startswith(".")]
    assert dirs == ["translate-en_fr"]

    manager.remove("en", "fr")
    assert not manager.engine.is_installed("en", "fr")
    assert [p for p in manager.models_dir.iterdir() if not p.name.startswith(".")] == []


def test_expected_direction_mismatch(manager, tmp_path):
    pkg = make_package(tmp_path / "p.argosmodel", "en", "fr")
    with pytest.raises(ModelPackageError, match="does not match"):
        manager.install_archive(pkg, allow_unpinned=True, expected_direction=("en", "de"))


def test_failed_install_keeps_existing_model(manager, tmp_path, monkeypatch):
    manager.install_archive(make_package(tmp_path / "a.argosmodel", "en", "fr", "1.0"), allow_unpinned=True)

    def boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(manager, "_extract", boom)
    with pytest.raises(OSError):
        manager.install_archive(make_package(tmp_path / "b.argosmodel", "en", "fr", "2.0"),
                                allow_unpinned=True)
    assert manager.engine.installed_models()[("en", "fr")].version == "1.0"
    assert not any(p.name.startswith(".staging-") for p in manager.models_dir.iterdir())


def test_cancelled_install_keeps_state(manager, tmp_path):
    pkg = make_package(tmp_path / "a.argosmodel", "en", "fr")
    with pytest.raises(OperationCancelledError):
        manager.install_archive(pkg, allow_unpinned=True, cancelled=lambda: True)
    assert manager.engine.installed_models() == {}


def test_cleanup_leftovers(manager):
    (manager.models_dir / ".staging-abc").mkdir()
    (manager.models_dir / ".trash-abc").mkdir()
    (manager.models_dir / ".downloads").mkdir()
    (manager.models_dir / ".downloads" / "x.part").write_bytes(b"1")
    manager.cleanup_leftovers()
    names = {p.name for p in manager.models_dir.iterdir()}
    assert names == {".downloads"}
    assert list((manager.models_dir / ".downloads").iterdir()) == []


def test_interrupted_swap_restores_previous_version(manager, tmp_path):
    manager.install_archive(make_package(tmp_path / "a.argosmodel", "en", "fr", "1.0"), allow_unpinned=True)
    path = manager.engine.installed_models()[("en", "fr")].path
    path.rename(manager.models_dir / ".old-123")  # simulate crash mid-swap
    manager.engine.refresh()
    assert not manager.engine.is_installed("en", "fr")
    manager.cleanup_leftovers()
    manager.engine.refresh()
    assert manager.engine.is_installed("en", "fr")


def test_rmtree_refuses_outside_models_dir(manager, tmp_path):
    outside = tmp_path / "precious"
    outside.mkdir()
    with pytest.raises(ModelPackageError):
        manager._rmtree(outside)
    assert outside.exists()


def test_statuses_cover_all_directions(manager):
    rows = manager.statuses()
    assert len(rows) == 20
    assert all(r.pinned is not None for r in rows)
    assert all(r.installed is None for r in rows)


# --- downloads -------------------------------------------------------------
class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length: int | None = None):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


URL = "https://argos-net.com/v1/translate-en_fr-1_9.argosmodel"


def test_download_rejects_untrusted_urls(manager):
    for url in ("http://argos-net.com/v1/a.argosmodel", "https://example.com/a.argosmodel",
                "file:///C:/a.argosmodel", "https://argos-net.com/v1/../a.argosmodel"):
        with pytest.raises(ModelDownloadError):
            manager.download(url, None, None)


def test_download_verifies_checksum(manager, monkeypatch):
    payload = b"model-bytes" * 100
    monkeypatch.setattr(mm._OPENER, "open", lambda *a, **k: FakeResponse(payload))
    good = hashlib.sha256(payload).hexdigest()
    seen = []
    path = manager.download(URL, good, len(payload), progress=lambda d, t: seen.append((d, t)))
    assert path.read_bytes() == payload
    assert seen[-1] == (len(payload), len(payload))
    path.unlink()

    with pytest.raises(ModelDownloadError, match="integrity"):
        manager.download(URL, "0" * 64, len(payload))
    assert list((manager.models_dir / ".downloads").glob("*.part")) == []


def test_download_size_mismatch_and_truncation(manager, monkeypatch):
    payload = b"x" * 1000
    monkeypatch.setattr(mm._OPENER, "open", lambda *a, **k: FakeResponse(payload, length=999))
    with pytest.raises(ModelDownloadError, match="size"):
        manager.download(URL, None, 1000)
    monkeypatch.setattr(mm._OPENER, "open", lambda *a, **k: FakeResponse(payload[:500], length=0))
    with pytest.raises(ModelDownloadError, match="incomplete"):
        manager.download(URL, None, 1000)
    assert list((manager.models_dir / ".downloads").glob("*.part")) == []


def test_download_network_failure_is_reported(manager, monkeypatch):
    def fail(*a, **k):
        raise OSError("connection reset")

    monkeypatch.setattr(mm._OPENER, "open", fail)
    with pytest.raises(ModelDownloadError, match="interrupted"):
        manager.download(URL, None, None)


def test_download_cancel(manager, monkeypatch):
    monkeypatch.setattr(mm._OPENER, "open", lambda *a, **k: FakeResponse(b"x" * 10))
    with pytest.raises(OperationCancelledError):
        manager.download(URL, None, None, cancelled=lambda: True)


def test_plan_download_prefers_pinned(manager):
    url, sha, size, pinned = manager.plan_download("en", "fr")
    assert pinned and sha == registry.pinned_for("en", "fr").sha256 and size > 0
    with pytest.raises(Exception):
        manager.plan_download("fr", "de")


def test_plan_download_unpinned_update_needs_permission(manager):
    manager._remote = registry.parse_index([{
        "from_code": "en", "to_code": "fr", "package_version": "2.0",
        "links": ["https://argos-net.com/v1/translate-en_fr-2_0.argosmodel"]}])
    url, sha, _size, pinned = manager.plan_download("en", "fr")
    assert pinned and "1_9" in url  # without permission: stays on verified version
    url, sha, _size, pinned = manager.plan_download("en", "fr", allow_unpinned=True)
    assert not pinned and sha is None and "2_0" in url
