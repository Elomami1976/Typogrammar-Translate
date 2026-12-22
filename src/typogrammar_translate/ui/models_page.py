"""Language model management screen."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import language_policy as policy
from ..core import model_registry as registry
from ..core.exceptions import ModelPackageError
from ..core.model_manager import ModelStatus, inspect_archive
from .app_context import AppContext
from .widgets.language_combo import LanguageCombo, badge_icon

COLUMNS = ["Direction", "Status", "Installed", "Available", "Size", "Integrity", "License", ""]


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"  # pragma: no cover


class ModelsPage(QWidget):
    def __init__(self, ctx: AppContext, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._queue: list[tuple] = []
        self._current = None
        self._current_label = ""
        self._statuses: list[ModelStatus] = []

        title = QLabel("Language Models")
        title.setObjectName("PageTitle")
        intro = QLabel(
            "Each translation direction uses its own offline model. Models are downloaded "
            "once from the Argos Translate package repository and then work without internet."
        )
        intro.setObjectName("Muted")
        intro.setWordWrap(True)

        # --- toolbar ---
        self.lang_combo = LanguageCombo("Language for both directions")
        self.lang_combo.setObjectName("")
        self.lang_combo.set_codes(list(policy.NON_ENGLISH_CODES), "ar")
        self.both_btn = QPushButton("Install both directions")
        self.both_btn.setObjectName("AccentButton")
        self.both_btn.setToolTip("Install English → language and language → English")
        self.all_btn = QPushButton("Install all missing")
        self.refresh_btn = QPushButton("Check for model updates")
        self.refresh_btn.setToolTip("Download the model index from the Argos package repository")
        self.import_btn = QPushButton("Import .argosmodel…")
        self.import_btn.setToolTip("Install a model package file from this computer")

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(QLabel("Language:"))
        bar.addWidget(self.lang_combo)
        bar.addWidget(self.both_btn)
        bar.addStretch(1)
        bar.addWidget(self.all_btn)
        bar.addWidget(self.refresh_btn)
        bar.addWidget(self.import_btn)

        # --- table ---
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setAccessibleName("Translation models")
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(6, QHeaderView.Interactive)
        self.table.setColumnWidth(6, 200)
        self.table.verticalHeader().setDefaultSectionSize(44)

        # --- progress ---
        self.progress_label = QLabel("")
        self.progress_label.setObjectName("StatusLabel")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(10)
        self.cancel_btn = QPushButton("Cancel")
        prow = QHBoxLayout()
        prow.addWidget(self.progress_label, 1)
        prow.addWidget(self.progress, 2)
        prow.addWidget(self.cancel_btn)
        self.progress_frame = QFrame()
        self.progress_frame.setLayout(prow)
        self.progress_frame.hide()

        # --- footer ---
        self.storage_label = QLabel()
        self.storage_label.setObjectName("Muted")
        self.storage_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.open_folder_btn = QPushButton("Open models folder")
        foot = QHBoxLayout()
        foot.addWidget(self.storage_label, 1)
        foot.addWidget(self.open_folder_btn)

        self.message = QLabel("")
        self.message.setObjectName("StatusLabel")
        self.message.setWordWrap(True)

        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(12)
        cl.addWidget(title)
        cl.addWidget(intro)
        cl.addLayout(bar)
        cl.addWidget(self.table, 1)
        cl.addWidget(self.progress_frame)
        cl.addWidget(self.message)
        cl.addLayout(foot)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 16, 14)
        outer.addWidget(card)

        self.lang_combo.codeChanged.connect(lambda _c: self._update_buttons())
        self.both_btn.clicked.connect(self._install_both)
        self.all_btn.clicked.connect(self._install_all)
        self.refresh_btn.clicked.connect(self._refresh_index)
        self.import_btn.clicked.connect(self._import)
        self.cancel_btn.clicked.connect(self._cancel)
        self.open_folder_btn.clicked.connect(self._open_folder)
        ctx.models_changed.connect(self.reload)

        ctx.manager.load_cached_index()
        self.reload()

    # ------------------------------------------------------------------
    def reload(self) -> None:
        self._statuses = self.ctx.manager.statuses()
        self.table.setRowCount(len(self._statuses))
        for row, st in enumerate(self._statuses):
            self._fill_row(row, st)
        self._update_storage()
        self._update_buttons()

    def _fill_row(self, row: int, st: ModelStatus) -> None:
        src, tgt = st.direction
        label = f"{policy.language_name(src)} → {policy.language_name(tgt)}"
        item = QTableWidgetItem(badge_icon(tgt if src == "en" else src, 22), label)
        item.setData(Qt.UserRole, st.direction)
        self.table.setItem(row, 0, item)
        m = st.installed
        if m is not None:
            status = "Update available" if st.update_available else "Installed"
        else:
            status = "Not installed"
        self.table.setItem(row, 1, QTableWidgetItem(status))
        self.table.setItem(row, 2, QTableWidgetItem(m.version if m else "—"))
        avail = st.available_version or "—"
        self.table.setItem(row, 3, QTableWidgetItem(avail))
        self.table.setItem(row, 4, QTableWidgetItem(human_size(m.size_bytes()) if m else (
            human_size(st.pinned.size) + " download" if st.pinned else "—")))
        if m is None:
            integrity = "—"
        elif m.verified:
            integrity = "Verified (SHA-256)"
        else:
            integrity = "Unverified package"
        it = QTableWidgetItem(integrity)
        if m is not None and not m.verified:
            it.setToolTip("This package was installed without a pinned checksum.")
        self.table.setItem(row, 5, it)
        lic = st.pinned.license if st.pinned else "See package README"
        short = "CC BY 4.0" if lic.startswith("CC BY") else "Not stated"
        li = QTableWidgetItem(short)
        li.setToolTip(lic)
        self.table.setItem(row, 6, li)

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(4, 2, 4, 2)
        al.setSpacing(6)
        name = label
        if m is None:
            b = QPushButton("Install")
            b.setObjectName("AccentButton")
            b.setAccessibleName(f"Install {name}")
            b.clicked.connect(lambda _=False, d=st.direction: self._enqueue_install([d]))
            al.addWidget(b)
        else:
            if st.update_available:
                u = QPushButton("Update")
                u.setObjectName("AccentButton")
                u.setAccessibleName(f"Update {name}")
                u.clicked.connect(lambda _=False, s=st: self._update(s))
                al.addWidget(u)
            r = QPushButton("Remove")
            r.setAccessibleName(f"Remove {name}")
            r.clicked.connect(lambda _=False, d=st.direction: self._remove(d))
            al.addWidget(r)
        self.table.setCellWidget(row, 7, actions)

    def _update_storage(self) -> None:
        total = self.ctx.manager.storage_bytes()
        count = len(self.ctx.engine.installed_models())
        self.storage_label.setText(
            f"{count} of {len(registry.PINNED_MODELS)} models installed • {human_size(total)} used • "
            f"{self.ctx.manager.models_dir}"
        )

    def _update_buttons(self) -> None:
        busy = self._current is not None
        missing = any(s.installed is None for s in self._statuses)
        self.all_btn.setEnabled(missing and not busy)
        self.refresh_btn.setEnabled(not busy)
        self.import_btn.setEnabled(not busy)
        code = self.lang_combo.current_code()
        installed = self.ctx.engine.installed_models()
        both_missing = ("en", code) not in installed or (code, "en") not in installed
        self.both_btn.setEnabled(both_missing and not busy)
        self.lang_combo.setEnabled(True)
        for row in range(self.table.rowCount()):
            w = self.table.cellWidget(row, 7)
            if w:
                w.setEnabled(not busy)

    def _show_message(self, text: str, error: bool = False) -> None:
        self.message.setText(text)
        self.message.setObjectName("ErrorLabel" if error else "StatusLabel")
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)

    # ------------------------------------------------------------------
    def _install_both(self) -> None:
        code = self.lang_combo.current_code()
        installed = self.ctx.engine.installed_models()
        dirs = [d for d in (("en", code), (code, "en")) if d not in installed]
        self._enqueue_install(dirs)

    def _install_all(self) -> None:
        dirs = [s.direction for s in self._statuses if s.installed is None]
        self._enqueue_install(dirs)

    def _enqueue_install(self, directions: list[tuple[str, str]], allow_unpinned: bool = False) -> None:
        for d in directions:
            if ("install", d, allow_unpinned) not in self._queue:
                self._queue.append(("install", d, allow_unpinned))
        self._run_next()

    def _update(self, st: ModelStatus) -> None:
        remote = st.remote
        if remote is not None and not remote.is_pinned:
            ans = QMessageBox.question(
                self,
                "Install unverified update?",
                f"Version {remote.version} of the {policy.language_name(st.source)} → "
                f"{policy.language_name(st.target)} model is available from the Argos package "
                "repository, but it is not in this release's list of checksum-verified models.\n\n"
                "It will be downloaded over HTTPS from argos-net.com and checked for a valid "
                "structure, but its contents cannot be verified against a trusted checksum.\n\n"
                "Install it anyway?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            self._enqueue_install([st.direction], allow_unpinned=True)
        else:
            self._enqueue_install([st.direction])

    def _remove(self, direction: tuple[str, str]) -> None:
        src, tgt = direction
        ans = QMessageBox.question(
            self,
            "Remove model",
            f"Remove the {policy.language_name(src)} → {policy.language_name(tgt)} model? "
            "You can download it again later.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        self._queue.append(("remove", direction, False))
        self._run_next()

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import model package", str(Path.home() / "Downloads"),
            "Argos model packages (*.argosmodel)",
        )
        if not path:
            return
        self._queue.append(("import", Path(path), False))
        self._run_next()

    def _refresh_index(self) -> None:
        self._queue.append(("index", None, False))
        self._run_next()

    def _open_folder(self) -> None:
        d = self.ctx.manager.models_dir
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def _cancel(self) -> None:
        self._queue.clear()
        if self._current is not None:
            self._current.cancel()
            self.progress_label.setText("Cancelling…")

    # ------------------------------------------------------------------
    def _run_next(self) -> None:
        if self._current is not None or not self._queue:
            self._update_buttons()
            return
        kind, arg, allow = self._queue.pop(0)
        mgr = self.ctx.manager
        self.progress_frame.show()
        self.progress.setRange(0, 0)
        self._show_message("")

        if kind == "install":
            src, tgt = arg
            label = f"{policy.language_name(src)} → {policy.language_name(tgt)}"
            self._current_label = f"Downloading {label}"

            def work(progress, cancelled):
                return mgr.download_and_install(src, tgt, allow, progress, cancelled)

            done_msg = f"Installed {label}."
        elif kind == "remove":
            src, tgt = arg
            label = f"{policy.language_name(src)} → {policy.language_name(tgt)}"
            self._current_label = f"Removing {label}"

            def work(_p, _c):
                mgr.remove(src, tgt)

            done_msg = f"Removed {label}."
        elif kind == "import":
            path: Path = arg
            self._current_label = f"Importing {path.name}"
            if not self._confirm_import(path):
                self.progress_frame.hide()
                self._run_next()
                return

            def work(_p, cancelled):
                return mgr.install_archive(path, allow_unpinned=True, cancelled=cancelled)

            done_msg = f"Imported {path.name}."
        else:
            self._current_label = "Checking the model repository"

            def work(_p, _c):
                return mgr.refresh_index()

            done_msg = "Model list updated."

        self.progress_label.setText(self._current_label + "…")
        self._current = self.ctx.run(
            "model",
            work,
            on_done=lambda _r: self._finished(done_msg),
            on_error=lambda msg, _e: self._finished(msg, error=True),
            on_progress=self._on_progress,
            on_cancel=lambda: self._finished("Operation cancelled.", error=False),
        )
        self._update_buttons()

    def _confirm_import(self, path: Path) -> bool:
        try:
            info = inspect_archive(path)
        except ModelPackageError as exc:
            self._show_message(str(exc), error=True)
            return False
        except OSError as exc:
            self._show_message(f"Cannot read the file: {exc}", error=True)
            return False
        if info.pinned is not None:
            return True
        ans = QMessageBox.question(
            self,
            "Import unverified package?",
            f"{path.name} is a valid {policy.language_name(info.source)} → "
            f"{policy.language_name(info.target)} package (version {info.version}), but it does "
            "not match any checksum-verified model for this release.\n\n"
            "Only import packages from sources you trust. Install it?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return ans == QMessageBox.Yes

    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, 1000)
            self.progress.setValue(int(done * 1000 / total))
            self.progress_label.setText(
                f"{self._current_label}… {human_size(done)} of {human_size(total)}"
            )
            if done >= total:
                self.progress.setRange(0, 0)
                self.progress_label.setText(f"{self._current_label}: verifying and installing…")
        else:
            self.progress_label.setText(f"{self._current_label}… {human_size(done)}")

    def _finished(self, message: str, error: bool = False) -> None:
        self._current = None
        self.progress_frame.hide()
        self._show_message(message, error)
        self.ctx.models_changed.emit()
        if self._queue:
            self._run_next()
        else:
            self._update_buttons()

    @property
    def busy(self) -> bool:
        return self._current is not None


def open_path(path: Path) -> None:  # pragma: no cover - shell integration
    os.startfile(str(path))  # noqa: S606
