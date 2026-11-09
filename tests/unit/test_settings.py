import json
import os

from typogrammar_translate.services import settings_service as ss


def test_defaults(tmp_path):
    svc = ss.SettingsService(tmp_path)
    s = svc.settings
    assert s.theme == "system"
    assert (s.default_source, s.default_target) == ("en", "ar")
    assert s.max_chars == 5000
    assert s.check_updates is False


def test_roundtrip(tmp_path):
    svc = ss.SettingsService(tmp_path)
    svc.update(theme="dark", font_size=20, default_source="ja", default_target="en",
               max_chars=12000, check_updates=True)
    again = ss.SettingsService(tmp_path).settings
    assert again.theme == "dark"
    assert again.font_size == 20
    assert (again.default_source, again.default_target) == ("ja", "en")
    assert again.max_chars == 12000
    assert again.check_updates is True


def test_atomic_write_leaves_no_temp_files(tmp_path):
    svc = ss.SettingsService(tmp_path)
    for i in range(5):
        svc.update(font_size=12 + i)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]


def test_corrupted_file_is_backed_up_and_defaults_used(tmp_path):
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    svc = ss.SettingsService(tmp_path)
    assert svc.settings.theme == "system"
    assert (tmp_path / "settings.json.corrupt").exists()
    svc.save()
    assert json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))["theme"] == "system"


def test_wrong_root_type(tmp_path):
    (tmp_path / "settings.json").write_text("[1, 2]", encoding="utf-8")
    assert ss.SettingsService(tmp_path).settings.theme == "system"


def test_invalid_values_are_sanitized(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({
        "theme": "neon", "font_size": 999, "max_chars": -5, "default_source": "fr",
        "default_target": "de", "check_updates": "yes", "unknown_key": 1, "models_dir": "relative/path",
    }), encoding="utf-8")
    s = ss.SettingsService(tmp_path).settings
    assert s.theme == "system"
    assert s.font_size == ss.MAX_FONT
    assert s.max_chars == ss.MIN_CHARS
    assert (s.default_source, s.default_target) == ("en", "ar")  # illegal pair corrected
    assert s.check_updates is False
    assert s.models_dir == ""


def test_models_dir_in_program_files_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("ProgramFiles", r"C:\Program Files")
    assert not ss.is_safe_models_dir(ss.Path(r"C:\Program Files\TypoGrammar\models"))
    assert ss.is_safe_models_dir(tmp_path)


def test_user_data_dir_uses_localappdata(monkeypatch, tmp_path):
    monkeypatch.delenv("TYPOGRAMMAR_DATA_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert ss.user_data_dir() == tmp_path / "TypoGrammar" / "Translate"
    assert ss.default_models_dir() == tmp_path / "TypoGrammar" / "Translate" / "models"
    assert "Program Files" not in os.fspath(ss.user_data_dir())
