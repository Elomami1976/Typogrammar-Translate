"""Application entry point."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path


def _configure_logging(data_dir: Path) -> None:
    """Local log file only. Translation text is never logged."""
    handlers: list[logging.Handler] = []
    try:
        log_dir = data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            log_dir / "app.log", maxBytes=512_000, backupCount=2, encoding="utf-8"))
    except OSError:
        pass
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO if os.environ.get("TYPOGRAMMAR_DEBUG") else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def _set_app_user_model_id() -> None:
    """Give the process its own taskbar identity (correct icon grouping)."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "TypoGrammar.Translate.1"
            )
        except Exception:
            pass


def build_app(argv: list[str] | None = None, speech_backend_factory=None):
    """Create QApplication, services and the main window (used by tests too)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication, QIcon
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME, ORG_NAME, __version__
    from .core.model_manager import ModelManager
    from .core.translator import TranslationEngine
    from .resources import resource_path
    from .services.settings_service import SettingsService, user_data_dir
    from .services.speech_service import SpeechService
    from .ui.app_context import AppContext
    from .ui.main_window import MainWindow

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(resource_path("icons/app_icon.ico"))))
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    font.setFamilies(["Segoe UI", "Yu Gothic UI", "Meiryo UI", "Segoe UI Symbol"])
    app.setFont(font)

    settings = SettingsService(user_data_dir())
    models_dir = settings.settings.effective_models_dir()
    try:
        models_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        logging.getLogger(__name__).warning("Models folder unavailable; using default.")
        settings.settings.models_dir = ""
        models_dir = settings.settings.effective_models_dir()
        models_dir.mkdir(parents=True, exist_ok=True)
    engine = TranslationEngine(models_dir, max_chars=settings.settings.max_chars)
    manager = ModelManager(engine)
    try:
        manager.cleanup_leftovers()
    except Exception:
        logging.getLogger(__name__).warning("Could not clean up temporary model files.")
    engine.refresh()
    speech = SpeechService(speech_backend_factory) if speech_backend_factory else SpeechService()
    ctx = AppContext(settings, engine, manager, speech)
    window = MainWindow(ctx)
    return app, ctx, window


MUTEX_NAME = "TypoGrammarTranslate.SingleInstance"
_mutex_handle = None


def _acquire_single_instance() -> bool:
    """Named mutex: one instance at a time (also lets the installer detect us)."""
    global _mutex_handle
    if sys.platform != "win32":
        return True
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _mutex_handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    ERROR_ALREADY_EXISTS = 183
    return kernel32.GetLastError() != ERROR_ALREADY_EXISTS


def main(argv: list[str] | None = None) -> int:
    from .services.settings_service import user_data_dir

    args = list(argv if argv is not None else sys.argv)
    _configure_logging(user_data_dir())
    if "--self-test" in args:
        from . import selftest

        return selftest.main(args)
    _set_app_user_model_id()
    if not _acquire_single_instance():
        from PySide6.QtWidgets import QApplication, QMessageBox

        _app = QApplication(argv if argv is not None else sys.argv)
        QMessageBox.information(None, "TypoGrammar Translate",
                                "TypoGrammar Translate is already running.")
        return 0
    app, ctx, window = build_app(argv)
    window.show()
    if ctx.settings.check_updates:
        def announce(info) -> None:
            window.translate_page._set_status(
                f"TypoGrammar Translate {info.latest} is available — see Settings › "
                "Software updates.")

        window.settings_page.check_updates(on_available=announce)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
