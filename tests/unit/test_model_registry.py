from typogrammar_translate.core import language_policy as policy
from typogrammar_translate.core import model_registry as registry


def test_pinned_manifest_covers_exactly_the_permitted_directions():
    assert {m.direction for m in registry.PINNED_MODELS} == set(policy.PERMITTED_DIRECTIONS)
    assert len(registry.PINNED_MODELS) == 20


def test_pinned_entries_are_well_formed():
    for m in registry.PINNED_MODELS:
        assert len(m.sha256) == 64 and int(m.sha256, 16) >= 0
        assert m.size > 1_000_000
        assert registry._trusted_https(m.url)
        assert m.url.endswith(f"translate-{m.source}_{m.target}-{m.version.replace('.', '_')}.argosmodel")
    assert len({m.sha256 for m in registry.PINNED_MODELS}) == 20


def test_pinned_lookup():
    m = registry.pinned_for("en", "ja")
    assert m is not None and m.version == "1.1"
    assert registry.pinned_by_sha(m.sha256.upper()) == m
    assert registry.pinned_for("fr", "de") is None
    zh = registry.pinned_for("zh", "en")
    assert zh is not None and zh.version == "1.9" and zh.license.startswith("CC BY")
    assert registry.pinned_for("en", "zt") is None


def _entry(src, tgt, ver="1.9", link=None, **extra):
    d = {
        "from_code": src, "to_code": tgt, "package_version": ver,
        "links": [link or f"https://argos-net.com/v1/translate-{src}_{tgt}-{ver.replace('.', '_')}.argosmodel"],
    }
    d.update(extra)
    return d


def test_parse_index_keeps_only_approved_direct_directions():
    idx = registry.parse_index([
        _entry("en", "fr"), _entry("fr", "de"), _entry("en", "zt"), _entry("ja", "en", "1.1"),
        _entry("zh", "en"),
    ])
    assert set(idx) == {("en", "fr"), ("ja", "en"), ("zh", "en")}


def test_parse_index_rejects_untrusted_links_and_bad_metadata():
    idx = registry.parse_index([
        _entry("en", "fr", link="http://argos-net.com/v1/x.argosmodel"),
        _entry("en", "es", link="https://evil.example.com/translate-en_es.argosmodel"),
        _entry("en", "de", link="ipfs://Qm123"),
        _entry("en", "it", ver="1.0; rm -rf"),
        _entry("en", "ru", type="sbd"),
        {"from_code": "en", "to_code": "pt", "package_version": "1.9", "links": "not-a-list"},
        "garbage",
        None,
    ])
    assert idx == {}


def test_parse_index_picks_highest_version_and_detects_pinned():
    idx = registry.parse_index([_entry("en", "fr", "1.9"), _entry("en", "fr", "2.0")])
    assert idx[("en", "fr")].version == "2.0"
    assert not idx[("en", "fr")].is_pinned
    idx = registry.parse_index([_entry("en", "fr", "1.9")])
    assert idx[("en", "fr")].is_pinned


def test_parse_index_non_list():
    assert registry.parse_index({"a": 1}) == {}


def test_version_tuple():
    assert registry.version_tuple("1.10") > registry.version_tuple("1.9")
    assert registry.version_tuple("x") == (0,)
