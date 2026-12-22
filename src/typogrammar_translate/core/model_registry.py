"""Registry of approved translation model packages.

The upstream Argos package index (``index.json``) does not publish checksums.
To authenticate downloads, TypoGrammar Translate ships a pinned manifest of
the exact package files that were downloaded, inspected and test-translated
for this release. A download whose SHA-256 digest does not match the pinned
value is rejected.

Newer package versions that appear in the upstream index are offered as
updates, but because no trusted checksum exists for them the user must
explicitly accept an *unpinned* install; such packages are still validated
structurally (metadata, direction, safe archive paths, required files).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import language_policy as policy

ARGOS_INDEX_URL = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
TRUSTED_DOWNLOAD_HOSTS = ("argos-net.com", "www.argos-net.com")


@dataclass(frozen=True)
class PinnedModel:
    source: str
    target: str
    version: str
    url: str
    sha256: str
    size: int
    license: str

    @property
    def code(self) -> str:
        return f"translate-{self.source}_{self.target}"

    @property
    def direction(self) -> tuple[str, str]:
        return (self.source, self.target)


_CC_BY = "CC BY 4.0 (derived from OPUS-MT)"
_UNSTATED = "Not stated by upstream - see package README"


def _m(src: str, tgt: str, ver: str, sha: str, size: int, lic: str) -> PinnedModel:
    url = f"https://argos-net.com/v1/translate-{src}_{tgt}-{ver.replace('.', '_')}.argosmodel"
    return PinnedModel(src, tgt, ver, url, sha, size, lic)


PINNED_MODELS: tuple[PinnedModel, ...] = (
    _m("en", "ar", "1.0", "e2a6e84337f7ebbb55f9dc61dcba3a861c0d786ae5a46fa198fd8d6473f5c775", 88502631, _UNSTATED),
    _m("ar", "en", "1.0", "bc98cd4e27ca1cebfae9b7086b2ebc635e4dbed45e7cb5f0891cb7d22feacfad", 81869670, _UNSTATED),
    _m("en", "fr", "1.9", "3a65ed83364f4e7b06e30f9dd823db1934899ed3ce839e63f46dc7b09dc797b4", 65472327, _CC_BY),
    _m("fr", "en", "1.9", "3b3052fee6bb1e8e8e632a26a723eb2a2c7710dfe73ba61ffd9b83e85d4f14c1", 66585033, _CC_BY),
    _m("en", "es", "1.0", "d698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4", 87503191, _UNSTATED),
    _m("es", "en", "1.9", "c54df2b62fceaf54a3ce5d97db6bf56efd7940063329f6778f4212d2acb370d4", 285208831, _CC_BY),
    _m("en", "pt", "1.9", "0c5350a2fa5b923de1346edc0d42e08e38bab2e33cede3a0b9a48eb4281ad8a9", 66179184, _CC_BY),
    _m("pt", "en", "1.9", "ae76df6f650895c16f2b582065014fab496755ca846ecb19fae81d51f332a38e", 69447231, _CC_BY),
    _m("en", "de", "1.3", "6cd847f0c06c9c66013e6b0932e07fd54a6d90894659c02bf6c5247b72fb25b1", 150508297, _UNSTATED),
    _m("de", "en", "1.3", "becc2b0011f8249fcb89be9ecb75ba0d876b1fab93c28ee6ff0420936897d637", 150512831, _UNSTATED),
    _m("en", "it", "1.0", "dde2180001a47904ecbbd688a41e35db8a040e4fd5b52e4f29b4bb499516ab32", 87660780, _UNSTATED),
    _m("it", "en", "1.0", "d2dd23b8b702f612b8127f07c7a0391f5f2a8b93344e6ddc9dd93c81824e85cb", 87190224, _UNSTATED),
    _m("en", "ru", "1.9", "591d743ae103752b88ffc38785c50421320f4eff93c8967e0d3d2e14d4e27811", 195746693, _UNSTATED),
    _m("ru", "en", "1.9", "e9ba8bf722d10a4a4c39f74289d5938fd47eac08dbe4ed0afd22d89445a5c3ac", 156239112, _UNSTATED),
    _m("en", "id", "1.9", "fe5773201222806cfc802a094c5758ada6c25e10dbdd306d0c46bf200aac25fd", 68010209, _CC_BY),
    _m("id", "en", "1.9", "b494f6109dd7ceae32cb44cc721a14039abce938dc773a70087e73301ef4fed4", 68650073, _CC_BY),
    _m("en", "ja", "1.1", "16300cc4eaa85320520cabcf433b63d01be40ef6966251de72043a083408f716", 120470284, _UNSTATED),
    _m("ja", "en", "1.1", "623e3477959a815eb0a5ef53e09079ae8f1f9d3bbcd230473baf28c03fb83335", 117155716, _UNSTATED),
    _m("en", "zh", "1.9", "433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab", 70743021, _CC_BY),
    _m("zh", "en", "1.9", "62e7af5a3a48b530e47b7b3e5c78c2de79073ecd815750d2bf3ab35b4a67da2d", 74481402, _CC_BY),
)

PINNED_BY_DIRECTION: dict[tuple[str, str], PinnedModel] = {m.direction: m for m in PINNED_MODELS}


def pinned_for(source: str, target: str) -> PinnedModel | None:
    return PINNED_BY_DIRECTION.get((source, target))


def pinned_by_sha(sha256: str) -> PinnedModel | None:
    sha = sha256.lower()
    for m in PINNED_MODELS:
        if m.sha256 == sha:
            return m
    return None


@dataclass(frozen=True)
class RemotePackage:
    """An entry from the upstream Argos index, filtered and validated."""

    source: str
    target: str
    version: str
    url: str
    pinned: PinnedModel | None

    @property
    def is_pinned(self) -> bool:
        return self.pinned is not None and self.pinned.version == self.version and \
            self.pinned.url == self.url


def _valid_version(text: object) -> bool:
    if not isinstance(text, str) or not 0 < len(text) <= 20:
        return False
    return all(part.isdigit() for part in text.split("."))


def _trusted_https(url: object) -> bool:
    from urllib.parse import urlparse

    if not isinstance(url, str) or len(url) > 500:
        return False
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname in TRUSTED_DOWNLOAD_HOSTS
        and parsed.path.endswith(".argosmodel")
        and ".." not in parsed.path
    )


def parse_index(entries: object) -> dict[tuple[str, str], RemotePackage]:
    """Validate upstream index JSON and keep only approved direct directions.

    Unknown fields are ignored; nothing in the metadata is executed. Only
    HTTPS links on the trusted Argos download host are accepted.
    """
    out: dict[tuple[str, str], RemotePackage] = {}
    if not isinstance(entries, list):
        return out
    for e in entries:
        if not isinstance(e, dict):
            continue
        if e.get("type", "translate") != "translate":
            continue
        src, tgt = e.get("from_code"), e.get("to_code")
        if not policy.is_permitted(src, tgt):
            continue
        version = e.get("package_version")
        if not _valid_version(version):
            continue
        links = e.get("links")
        if not isinstance(links, list):
            continue
        url = next((u for u in links if _trusted_https(u)), None)
        if url is None:
            continue
        key = (src, tgt)
        pkg = RemotePackage(src, tgt, version, url, PINNED_BY_DIRECTION.get(key))
        prev = out.get(key)
        if prev is None or version_tuple(version) > version_tuple(prev.version):
            out[key] = pkg
    return out


def version_tuple(text: str) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in str(text).split("."))
    except ValueError:
        return (0,)
