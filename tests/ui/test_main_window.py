"""UI tests with pytest-qt.

Unless TYPOGRAMMAR_TEST_MODELS_DIR is set, these run with an empty models
folder and a fake speech backend; tests that patch the engine verify UI flow
only and are not evidence of real model inference.
"""

from __future__ import annotations

import json
import os

import pytest
from PySide6.QtCore import Qt

from typogrammar_translate.core import language_policy as policy
from typogrammar_translate.services.settings_service import SettingsService
from typogrammar_translate.services.speech_service import Voice

from ..conftest import FakeSpeechBackend

EN = Voice("tok-en", "Fake English", (0x409,), "onecore")
AR = Voice("tok-ar", "Fake Arabic", (0x401,), "onecore")


@pytest.fixture
def make_window(qtbot, data_dir, monkeypatch):
    created = []

    def factory(voices=(EN,), models_dir: str | None = None):
        if models_dir:
            (data_dir / "settings.json").write_text(json.dumps({"models_dir": models_dir}), encoding="utf-8")
        from typogrammar_translate.main import build_app

        backend = FakeSpeechBackend(list(voices))
        app, ctx, win = build_app(["test"], speech_backend_factory=lambda: backend)
        ctx.speech.voices(timeout=2)
        qtbot.addWidget(win)
        win.show()
        qtbot.waitExposed(win)
        created.append(ctx)
        win.translate_page._update_controls()
        return ctx, win, backend

    yield factory
    for ctx in created:
        ctx.shutdown()


def test_startup(make_window):
    ctx, win, _ = make_window()
    assert win.windowTitle() == "TypoGrammar Translate"
    assert set(win.sidebar.buttons) == {"translate", "models", "settings", "about"}
    assert win.current_page() == "translate"
    page = win.translate_page
    assert page.source == "en" and page.target == "ar"
    assert page.source_panel.edit.isReadOnly() is False
    assert page.target_panel.edit.isReadOnly() is True
    assert page.source_panel.counter.text() == "0 / 5,000"


def test_language_selection_never_creates_illegal_pair(make_window, qtbot):
    _ctx, win, _ = make_window()
    page = win.translate_page
    for code in policy.SUPPORTED_CODES:
        page.source_combo.set_current_code(code)
        assert policy.is_permitted(page.source, page.target)
        if code == "en":
            targets = [page.target_combo.itemData(i) for i in range(page.target_combo.count())]
            assert targets == list(policy.NON_ENGLISH_CODES)
            assert page.target_combo.isEnabled()
        else:
            assert page.target == "en"
            assert page.target_combo.count() == 1
            assert not page.target_combo.isEnabled()


def test_swap(make_window):
    _ctx, win, _ = make_window()
    page = win.translate_page
    page.set_pair("en", "ja")
    page.source_panel.set_text("Hello")
    page.target_panel.set_text("こんにちは")
    page.swap_btn.click()
    assert (page.source, page.target) == ("ja", "en")
    assert page.source_panel.text() == "こんにちは"
    assert page.target_panel.text() == ""
    page.swap_btn.click()
    assert (page.source, page.target) == ("en", "ja")


def test_arabic_is_right_to_left(make_window):
    _ctx, win, _ = make_window()
    page = win.translate_page
    page.set_pair("en", "ar")
    opt = page.target_panel.edit.document().defaultTextOption()
    assert opt.textDirection() == Qt.RightToLeft
    assert page.source_panel.edit.document().defaultTextOption().textDirection() == Qt.LeftToRight
    page.swap()
    assert page.source_panel.edit.document().defaultTextOption().textDirection() == Qt.RightToLeft


def test_missing_model_offers_language_models(make_window, qtbot):
    _ctx, win, _ = make_window()
    page = win.translate_page
    page.source_panel.set_text("Hello")
    qtbot.mouseClick(page.translate_btn, Qt.LeftButton)
    assert "not installed" in page.status.text()
    assert page.models_link.isVisible()
    qtbot.mouseClick(page.models_link, Qt.LeftButton)
    assert win.current_page() == "models"


def test_translate_flow_async_with_stub_engine(make_window, qtbot, monkeypatch):
    """UI flow only: the engine is stubbed (not a real-model test)."""
    ctx, win, _ = make_window()
    page = win.translate_page
    monkeypatch.setattr(ctx.engine, "validate_request", lambda t, s, g: (s, g))
    monkeypatch.setattr(ctx.engine, "translate", lambda t, s, g, c=None: f"[{s}->{g}] {t}")
    page.source_panel.set_text("Hello world")
    qtbot.mouseClick(page.translate_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: page.target_panel.text() == "[en->ar] Hello world", timeout=5000)
    assert not page.busy
    assert page.translate_btn.isEnabled()


def test_stale_result_is_not_shown(make_window, qtbot, monkeypatch):
    """UI flow only: a result for outdated input must not overwrite the output."""
    import threading

    ctx, win, _ = make_window()
    page = win.translate_page
    gate = threading.Event()

    def slow(t, s, g, c=None):
        gate.wait(5)
        return "OLD RESULT"

    monkeypatch.setattr(ctx.engine, "validate_request", lambda t, s, g: (s, g))
    monkeypatch.setattr(ctx.engine, "translate", slow)
    page.source_panel.set_text("first")
    page.translate()
    assert page.busy
    page.source_panel.set_text("second")  # user edits while translating
    gate.set()
    qtbot.waitUntil(lambda: not page.busy, timeout=5000)
    assert page.target_panel.text() == ""
    assert "changed" in page.status.text()


def test_changing_language_cancels_running_translation(make_window, qtbot, monkeypatch):
    import threading

    ctx, win, _ = make_window()
    page = win.translate_page
    gate = threading.Event()
    monkeypatch.setattr(ctx.engine, "validate_request", lambda t, s, g: (s, g))
    monkeypatch.setattr(ctx.engine, "translate", lambda t, s, g, c=None: (gate.wait(5), "X")[1])
    page.source_panel.set_text("Hello")
    page.translate()
    page.target_combo.set_current_code("fr")
    assert not page.busy
    gate.set()
    qtbot.wait(300)
    assert page.target_panel.text() == ""


def test_character_limit_enforced_without_truncation(make_window, qtbot):
    ctx, win, _ = make_window()
    ctx.save_settings(max_chars=100)
    page = win.translate_page
    text = "a" * 150
    page.source_panel.set_text(text)
    assert page.source_panel.counter.text() == "150 / 100"
    assert page.source_panel.counter.property("over") is True
    page.translate()
    assert "limit" in page.status.text()
    assert page.source_panel.text() == text  # never silently truncated
    assert not page.busy


def test_speaker_disabled_without_voice(make_window):
    _ctx, win, _ = make_window(voices=(EN,))
    page = win.translate_page
    page.set_pair("en", "ar")
    page.source_panel.set_text("Hello")
    page.target_panel.set_text("مرحبا")
    page._update_controls()
    assert page.source_panel.speak_btn.isEnabled()
    assert not page.target_panel.speak_btn.isEnabled()
    assert "No Arabic voice" in page.target_panel.speak_btn.toolTip()


def test_speaker_enabled_with_voice_and_toggles(make_window, qtbot):
    _ctx, win, backend = make_window(voices=(EN, AR))
    page = win.translate_page
    page.set_pair("en", "ar")
    page.target_panel.set_text("مرحبا")
    page._update_controls()
    assert page.target_panel.speak_btn.isEnabled()
    qtbot.mouseClick(page.target_panel.speak_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: backend.spoken == [("مرحبا", "tok-ar")], timeout=3000)


def test_speaker_disabled_for_empty_text(make_window):
    _ctx, win, _ = make_window()
    page = win.translate_page
    page.source_panel.set_text("")
    page._update_controls()
    assert not page.source_panel.speak_btn.isEnabled()


def test_copy_and_clear(make_window, qtbot):
    from PySide6.QtGui import QGuiApplication

    _ctx, win, _ = make_window()
    page = win.translate_page
    page.source_panel.set_text("Copy me")
    qtbot.mouseClick(page.source_panel.copy_btn, Qt.LeftButton)
    assert QGuiApplication.clipboard().text() == "Copy me"
    qtbot.mouseClick(page.source_panel.clear_btn, Qt.LeftButton)
    assert page.source_panel.text() == ""


def test_navigation_and_shortcuts(make_window, qtbot):
    _ctx, win, _ = make_window()
    for key in ("models", "settings", "about", "translate"):
        qtbot.mouseClick(win.sidebar.buttons[key], Qt.LeftButton)
        assert win.current_page() == key
    assert win.models_page.table.rowCount() == 20


def test_settings_persistence(make_window, data_dir):
    ctx, win, _ = make_window()
    sp = win.settings_page
    sp.theme_group.button(2).click()  # dark
    sp.font_spin.setValue(18)
    sp.max_chars.setValue(8000)
    sp.def_src.set_current_code("ja")
    reloaded = SettingsService(data_dir).settings
    assert reloaded.theme == "dark"
    assert reloaded.font_size == 18
    assert reloaded.max_chars == 8000
    assert (reloaded.default_source, reloaded.default_target) == ("ja", "en")
    assert win.translate_page.source_panel.counter.text().endswith("8,000")


def test_voice_table_lists_missing_languages(make_window):
    _ctx, win, _ = make_window(voices=(EN,))
    win.show_page("settings")
    table = win.settings_page.voice_table
    texts = [table.item(r, 1).text() for r in range(table.rowCount())]
    assert "Fake English" in texts
    assert sum("No voice installed" in t for t in texts) == len(policy.SUPPORTED_CODES) - 1


@pytest.mark.parametrize("size", [(980, 660), (1320, 880), (1920, 1200)])
def test_responsive_layout_keeps_text_areas_large(make_window, qtbot, size):
    _ctx, win, _ = make_window()
    win.resize(*size)
    qtbot.wait(150)
    page = win.translate_page
    src, tgt = page.source_panel, page.target_panel
    assert abs(src.width() - tgt.width()) <= 4
    assert src.height() >= 0.5 * page.height()
    assert src.width() >= 0.4 * page.width()
    assert page.translate_btn.isVisible()
    assert page.translate_btn.geometry().bottom() <= page.height()


def test_real_translation_in_ui(make_window, qtbot):
    models = os.environ.get("TYPOGRAMMAR_TEST_MODELS_DIR")
    if not models:
        pytest.skip("TYPOGRAMMAR_TEST_MODELS_DIR not set")
    ctx, win, _ = make_window(models_dir=models)
    if not ctx.engine.is_installed("en", "ar"):
        pytest.skip("en->ar not installed")
    page = win.translate_page
    page.set_pair("en", "ar")
    page.source_panel.set_text("Learning a new language opens doors to new opportunities.")
    qtbot.mouseClick(page.translate_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: bool(page.target_panel.text()), timeout=60000)
    assert any("؀" <= c <= "ۿ" for c in page.target_panel.text())


def test_settings_page_reflects_external_changes(make_window):
    ctx, win, _ = make_window()
    ctx.save_settings(theme="light", font_size=21)
    win.show_page("settings")
    sp = win.settings_page
    checked = [b.property("theme") for b in sp.theme_group.buttons() if b.isChecked()]
    assert checked == ["light"]
    assert sp.font_spin.value() == 21
