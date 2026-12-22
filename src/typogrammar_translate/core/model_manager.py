"""Download, verify, install, update and remove translation model packages.

Safety properties:

* Downloads go to a temporary ``.part`` file inside the models directory and
  are verified (size + SHA-256 against the pinned manifest) before use.
* Archives are validated before extraction: one top-level folder, no absolute
  or parent-relative paths, no links, bounded size and file count, valid
  metadata for an approved direct direction, and the required model files.
* Extraction happens in a staging folder; the finished package is moved into
  place with a rename, and an existing version is only removed after the new
  one is in place. A failed or interrupted install never damages the
  existing installation.
* No code from a package or its metadata is ever executed.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import stat
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .. import __version__
from . import language_policy as policy
from . import model_registry as registry
from .exceptions import ModelDownloadError, ModelPackageError, OperationCancelledError
from .translator import INSTALL_INFO_FILE, InstalledModel, TranslationEngine, discover_models

log = logging.getLogger(__name__)

USER_AGENT = f"TypoGrammar-Translate/{__version__}"
MAX_ARCHIVE_BYTES = 1_000_000_000  # 1 GB compressed
MAX_UNPACKED_BYTES = 2_500_000_000
MAX_MEMBERS = 5000
MAX_INDEX_BYTES = 5_000_000
CHUNK = 1 << 16

ProgressCallback = Callable[[int, int], None]  # (done_bytes, total_bytes or 0)
CancelCheck = Callable[[], bool]


@dataclass
class ModelStatus:
    source: str
    target: str
    installed: InstalledModel | None
    remote: registry.RemotePackage | None
    pinned: registry.PinnedModel | None

    @property
    def direction(self) -> tuple[str, str]:
        return (self.source, self.target)

    @property
    def update_available(self) -> bool:
        if self.installed is None:
            return False
        best = self.available_version
        if not best:
            return False
        return registry.version_tuple(best) > registry.version_tuple(self.installed.version)

    @property
    def available_version(self) -> str:
        versions = []
        if self.remote:
            versions.append(self.remote.version)
        if self.pinned:
            versions.append(self.pinned.version)
        if not versions:
            return ""
        return max(versions, key=registry.version_tuple)


@dataclass(frozen=True)
class ArchiveInfo:
    root: str
    source: str
    target: str
    version: str
    sha256: str
    pinned: registry.PinnedModel | None


def sha256_file(path: Path, cancelled: CancelCheck | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            if cancelled and cancelled():
                raise OperationCancelledError("Cancelled.")
            block = fh.read(1 << 20)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def _member_is_link(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0xFFFF
    return stat.S_ISLNK(mode)


def _safe_member_path(name: str) -> PurePosixPath:
    if not name or "\\" in name or "\x00" in name or ":" in name:
        raise ModelPackageError(f"Unsafe path in package: {name!r}")
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ModelPackageError(f"Unsafe path in package: {name!r}")
    return p


def inspect_archive(path: Path) -> ArchiveInfo:
    """Validate a ``.argosmodel`` archive without extracting it."""
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ModelPackageError(f"Cannot read the package file: {exc.strerror}") from exc
    if size > MAX_ARCHIVE_BYTES:
        raise ModelPackageError("The package file is too large.")
    if not zipfile.is_zipfile(path):
        raise ModelPackageError("This file is not a valid Argos model package (.argosmodel).")
    try:
        with zipfile.ZipFile(path) as zf:
            members = zf.infolist()
            if not members or len(members) > MAX_MEMBERS:
                raise ModelPackageError("The package has an unexpected number of files.")
            roots: set[str] = set()
            total = 0
            names: set[str] = set()
            for info in members:
                p = _safe_member_path(info.filename)
                if _member_is_link(info):
                    raise ModelPackageError("The package contains a link, which is not allowed.")
                roots.add(p.parts[0])
                total += info.file_size
                names.add(str(p))
            if total > MAX_UNPACKED_BYTES:
                raise ModelPackageError("The package expands to an unexpectedly large size.")
            if len(roots) != 1:
                raise ModelPackageError("The package must contain exactly one top-level folder.")
            root = roots.pop()
            if root.startswith("."):
                raise ModelPackageError("Invalid package folder name.")
            meta_name = f"{root}/metadata.json"
            if meta_name not in names:
                raise ModelPackageError("The package has no metadata.json.")
            meta_info = zf.getinfo(meta_name)
            if meta_info.file_size > 1_000_000:
                raise ModelPackageError("metadata.json is too large.")
            try:
                meta = json.loads(zf.read(meta_name).decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ModelPackageError("metadata.json is not valid JSON.") from exc
            if not isinstance(meta, dict):
                raise ModelPackageError("metadata.json has an invalid structure.")
            if meta.get("type", "translate") != "translate":
                raise ModelPackageError("This package is not a translation model.")
            src, tgt = meta.get("from_code"), meta.get("to_code")
            if not policy.is_permitted(src, tgt):
                raise ModelPackageError(
                    f"This package translates {src!s} → {tgt!s}, which is not one of the "
                    "supported English directions."
                )
            if f"{root}/model/model.bin" not in names:
                raise ModelPackageError("The package is missing model/model.bin.")
            if f"{root}/sentencepiece.model" not in names and f"{root}/bpe.model" not in names:
                raise ModelPackageError("The package is missing its tokenizer model.")
            version = str(meta.get("package_version", ""))
            if not registry._valid_version(version):
                raise ModelPackageError("The package version is invalid.")
    except zipfile.BadZipFile as exc:
        raise ModelPackageError("The package archive is corrupted.") from exc
    digest = sha256_file(path)
    pinned = registry.pinned_by_sha(digest)
    if pinned is not None and pinned.direction != (src, tgt):
        raise ModelPackageError("Package metadata does not match its verified checksum entry.")
    return ArchiveInfo(root, src, tgt, version, digest, pinned)


class ModelManager:
    def __init__(self, engine: TranslationEngine) -> None:
        self.engine = engine
        self.models_dir = engine.models_dir
        self.cache_dir = self.models_dir.parent / "cache"
        self._remote: dict[tuple[str, str], registry.RemotePackage] = {}

    # -- housekeeping ---------------------------------------------------
    def ensure_dirs(self) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def cleanup_leftovers(self) -> None:
        """Remove staging/trash/partial files left by an interrupted operation."""
        if not self.models_dir.is_dir():
            return
        for entry in self.models_dir.iterdir():
            if entry.name.startswith((".staging-", ".trash-", ".old-")):
                if entry.name.startswith(".old-") and entry.is_dir():
                    self._recover_old(entry)
                    continue
                self._rmtree(entry)
        downloads = self.models_dir / ".downloads"
        if downloads.is_dir():
            for f in downloads.glob("*.part"):
                try:
                    f.unlink()
                except OSError:
                    pass

    def _recover_old(self, old_dir: Path) -> None:
        """If a swap was interrupted, restore the previous version."""
        model = None
        try:
            from .translator import load_installed_model

            model = load_installed_model(old_dir)
        except Exception:
            model = None
        if model is not None and model.direction not in discover_models(self.models_dir):
            target = self.models_dir / canonical_dir_name(*model.direction)
            if not target.exists():
                try:
                    old_dir.rename(target)
                    return
                except OSError:
                    pass
        self._rmtree(old_dir)

    def _rmtree(self, path: Path) -> None:
        if not self._inside_models_dir(path):
            raise ModelPackageError("Refusing to delete a path outside the models folder.")

        def onerror(func, p, _exc):
            try:
                os.chmod(p, stat.S_IWRITE)
                func(p)
            except OSError:
                pass

        if path.is_dir():
            shutil.rmtree(path, onexc=onerror)
        elif path.exists():
            path.unlink()

    def _inside_models_dir(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.models_dir.resolve())
        except ValueError:
            return False
        return path.resolve() != self.models_dir.resolve()

    # -- status ---------------------------------------------------------
    def statuses(self) -> list[ModelStatus]:
        installed = self.engine.installed_models()
        rows = []
        for src, tgt in sorted(
            policy.PERMITTED_DIRECTIONS,
            key=lambda d: (policy.NON_ENGLISH_CODES.index(d[0] if d[0] != "en" else d[1]),
                           d[0] != "en"),
        ):
            rows.append(
                ModelStatus(
                    src, tgt, installed.get((src, tgt)), self._remote.get((src, tgt)),
                    registry.pinned_for(src, tgt),
                )
            )
        return rows

    def storage_bytes(self) -> int:
        return sum(m.size_bytes() for m in self.engine.installed_models().values())

    # -- remote index ---------------------------------------------------
    def load_cached_index(self) -> bool:
        path = self.cache_dir / "index.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        self._remote = registry.parse_index(data)
        return True

    def refresh_index(self, timeout: float = 20.0) -> int:
        """Fetch the upstream package index (network). Returns approved entries."""
        req = urllib.request.Request(registry.ARGOS_INDEX_URL, headers={"User-Agent": USER_AGENT})  # noqa: S310
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                raw = resp.read(MAX_INDEX_BYTES + 1)
        except OSError as exc:
            raise ModelDownloadError(
                "Could not reach the model index. Check your internet connection."
            ) from exc
        if len(raw) > MAX_INDEX_BYTES:
            raise ModelDownloadError("The model index response was too large.")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ModelDownloadError("The model index is not valid JSON.") from exc
        self._remote = registry.parse_index(data)
        try:
            self.ensure_dirs()
            tmp = self.cache_dir / f".index-{uuid.uuid4().hex}.tmp"
            tmp.write_text(json.dumps(data), encoding="utf-8")
            os.replace(tmp, self.cache_dir / "index.json")
        except OSError:
            pass
        return len(self._remote)

    # -- download ---------------------------------------------------------
    def plan_download(self, source: str, target: str, allow_unpinned: bool = False
                      ) -> tuple[str, str | None, int | None, bool]:
        """Return (url, expected_sha, expected_size, pinned) for the best package."""
        src, tgt = policy.validate_direction(source, target)
        pinned = registry.pinned_for(src, tgt)
        remote = self._remote.get((src, tgt))
        if remote is not None and pinned is not None and not remote.is_pinned and \
                registry.version_tuple(remote.version) > registry.version_tuple(pinned.version):
            if allow_unpinned:
                return remote.url, None, None, False
        if pinned is not None:
            return pinned.url, pinned.sha256, pinned.size, True
        if remote is not None and allow_unpinned:
            return remote.url, None, None, False
        raise ModelDownloadError("No trusted package is available for this direction.")

    def download(
        self,
        url: str,
        expected_sha: str | None,
        expected_size: int | None,
        progress: ProgressCallback | None = None,
        cancelled: CancelCheck | None = None,
        timeout: float = 30.0,
    ) -> Path:
        if not registry._trusted_https(url):
            raise ModelDownloadError("Refusing to download from an untrusted location.")
        self.ensure_dirs()
        dl_dir = self.models_dir / ".downloads"
        dl_dir.mkdir(exist_ok=True)
        part = dl_dir / f"{uuid.uuid4().hex}.part"
        h = hashlib.sha256()
        done = 0
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310 - validated
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                if expected_size and total and total != expected_size:
                    raise ModelDownloadError("The server reported an unexpected file size.")
                limit = expected_size or MAX_ARCHIVE_BYTES
                with open(part, "wb") as fh:
                    while True:
                        if cancelled and cancelled():
                            raise OperationCancelledError("Download cancelled.")
                        block = resp.read(CHUNK)
                        if not block:
                            break
                        done += len(block)
                        if done > limit:
                            raise ModelDownloadError("The download is larger than expected.")
                        h.update(block)
                        fh.write(block)
                        if progress:
                            progress(done, expected_size or total)
        except (OperationCancelledError, ModelDownloadError):
            _unlink(part)
            raise
        except OSError as exc:
            _unlink(part)
            raise ModelDownloadError(
                "The download failed or was interrupted. Check your connection and try again."
            ) from exc
        if expected_size is not None and done != expected_size:
            _unlink(part)
            raise ModelDownloadError("The download is incomplete.")
        if expected_sha is not None and h.hexdigest() != expected_sha:
            _unlink(part)
            raise ModelDownloadError(
                "The downloaded file failed its integrity check (SHA-256 mismatch) and was discarded."
            )
        return part

    # -- install ----------------------------------------------------------
    def install_archive(
        self,
        archive: Path,
        allow_unpinned: bool = False,
        expected_direction: tuple[str, str] | None = None,
        cancelled: CancelCheck | None = None,
    ) -> InstalledModel:
        info = inspect_archive(archive)
        if expected_direction and (info.source, info.target) != tuple(expected_direction):
            raise ModelPackageError("The package does not match the requested language direction.")
        if info.pinned is None and not allow_unpinned:
            raise ModelPackageError(
                "This package is not in TypoGrammar Translate's list of verified models."
            )
        self.ensure_dirs()
        staging = self.models_dir / f".staging-{uuid.uuid4().hex}"
        staging.mkdir()
        try:
            self._extract(archive, staging, cancelled)
            new_dir = staging / info.root
            installed_info = {
                "sha256": info.sha256,
                "pinned": info.pinned is not None,
                "version": info.version,
                "installed_at": int(time.time()),
            }
            (new_dir / INSTALL_INFO_FILE).write_text(json.dumps(installed_info), encoding="utf-8")
            from .translator import load_installed_model

            model = load_installed_model(new_dir)
            if model is None or model.direction != (info.source, info.target):
                raise ModelPackageError("The extracted package is not a usable model.")
            if cancelled and cancelled():
                raise OperationCancelledError("Installation cancelled.")
            self._swap_into_place(new_dir, info.source, info.target)
        finally:
            if staging.exists():
                self._rmtree(staging)
        self.engine.refresh()
        result = self.engine.installed_models().get((info.source, info.target))
        if result is None:  # pragma: no cover
            raise ModelPackageError("The model was installed but could not be loaded.")
        return result

    def _extract(self, archive: Path, dest: Path, cancelled: CancelCheck | None) -> None:
        dest_resolved = dest.resolve()
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                if cancelled and cancelled():
                    raise OperationCancelledError("Installation cancelled.")
                rel = _safe_member_path(info.filename)
                target = (dest / Path(*rel.parts)).resolve()
                try:
                    target.relative_to(dest_resolved)
                except ValueError as exc:
                    raise ModelPackageError("Unsafe path in package.") from exc
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out, CHUNK)

    def _swap_into_place(self, new_dir: Path, source: str, target: str) -> None:
        final = self.models_dir / canonical_dir_name(source, target)
        existing = discover_models(self.models_dir).get((source, target))
        with self.engine.exclusive():
            self.engine.unload_all()
            old_paths: list[Path] = []
            # Move every existing package for this direction aside first.
            for entry in list(self.models_dir.iterdir()):
                if entry.name.startswith(".") or not entry.is_dir():
                    continue
                from .translator import load_installed_model

                m = load_installed_model(entry)
                if (m and m.direction == (source, target)) or entry == final:
                    aside = self.models_dir / f".old-{uuid.uuid4().hex}"
                    _retry_rename(entry, aside)
                    old_paths.append(aside)
            try:
                _retry_rename(new_dir, final)
            except OSError:
                # Roll back: restore the previous version.
                if existing is not None and old_paths:
                    try:
                        _retry_rename(old_paths[0], existing.path)
                        old_paths.pop(0)
                    except OSError:
                        pass
                raise
            for p in old_paths:
                self._rmtree(p)

    # -- remove -------------------------------------------------------------
    def remove(self, source: str, target: str) -> None:
        src, tgt = policy.validate_direction(source, target)
        model = self.engine.installed_models().get((src, tgt))
        if model is None:
            return
        if not self._inside_models_dir(model.path):
            raise ModelPackageError("The model is outside the managed models folder.")
        with self.engine.exclusive():
            self.engine.unload_all()
            trash = self.models_dir / f".trash-{uuid.uuid4().hex}"
            try:
                _retry_rename(model.path, trash)
            except OSError as exc:
                raise ModelPackageError(
                    "The model could not be removed because its files are in use or protected."
                ) from exc
            self._rmtree(trash)
        self.engine.refresh()

    # -- high-level ---------------------------------------------------------
    def download_and_install(
        self,
        source: str,
        target: str,
        allow_unpinned: bool = False,
        progress: ProgressCallback | None = None,
        cancelled: CancelCheck | None = None,
    ) -> InstalledModel:
        url, sha, size, _pinned = self.plan_download(source, target, allow_unpinned)
        part = self.download(url, sha, size, progress, cancelled)
        try:
            return self.install_archive(
                part, allow_unpinned=allow_unpinned, expected_direction=(source, target),
                cancelled=cancelled,
            )
        finally:
            _unlink(part)


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to HTTPS URLs."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not str(newurl).lower().startswith("https://"):
            raise urllib.error.HTTPError(newurl, code, "Insecure redirect refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_HttpsOnlyRedirect())


def canonical_dir_name(source: str, target: str) -> str:
    return f"translate-{source}_{target}"


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _retry_rename(src: Path, dst: Path, attempts: int = 5) -> None:
    """Rename with short retries (antivirus/indexers may briefly lock files)."""
    for i in range(attempts):
        try:
            os.rename(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.2 * (i + 1))
