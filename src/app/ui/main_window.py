from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QSize, QSortFilterProxyModel
from PyQt6.QtGui import QAction, QPixmap
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QListView, QLineEdit, QComboBox
)

from app.core.repo import JobRepo
from app.core.upload_repo import UploadRunRepo
from app.core.board_repo import BoardRepo
from app.ui.board_window import BoardWindow
from app.ui.metadata_editor import MetadataEditor
from app.ui.settings_dialog import SettingsDialog
from app.ui.upload_settings_dialog import UploadSettingsDialog
from app.ui.design_model import DesignListModel
from app.ui.design_delegate import DesignCardDelegate
from app.workers.upload_worker import UploadQueue, UploadTask
from app.core.settings import default_paths
from app.core.exporter import export_job_zip
from app.core.watchfolder import default_watch_folder
from app.workers.watch_folder_worker import WatchFolderThread
from app.core.logging import AppLogger
from app.ui.log_dock import LogDock
from app.workers.mba_worker import MBARunTask
from app.core.zip_importer import extract_biggest_png
from app.core.excel_export import export_excel_with_thumbs
from app.core.excel_bundle import export_excel_bundle_zip


class MainWindow(QMainWindow):
    def __init__(self, repo: JobRepo):
        super().__init__()
        self.repo = repo
        # reuse db handle from job repo
        self.uploads = UploadRunRepo(repo.db)
        self.board = BoardRepo(repo.db)
        self._board_win: BoardWindow | None = None
        self.setWindowTitle("MBA Uploader Assist (Python v1) — v0.1")
        self.resize(1200, 800)

        # menu
        m_file = self.menuBar().addMenu("Datei")
        act_import = QAction("Designs importieren…", self)
        act_import.triggered.connect(self.import_designs)
        m_file.addAction(act_import)

        act_import_zip = QAction("ZIP importieren…", self)
        act_import_zip.triggered.connect(self.import_zip)
        m_file.addAction(act_import_zip)

        act_export_excel = QAction("Export Excel (thumbnails)…", self)
        act_export_excel.triggered.connect(self.export_excel)
        m_file.addAction(act_export_excel)

        act_export_excel_zip = QAction("Export Excel Bundle (ZIP)…", self)
        act_export_excel_zip.triggered.connect(self.export_excel_bundle_zip)
        m_file.addAction(act_export_excel_zip)

        m_tools = self.menuBar().addMenu("Tools")
        act_settings = QAction("Settings…", self)
        act_settings.triggered.connect(self.open_settings)
        m_tools.addAction(act_settings)

        act_upload_settings = QAction("Upload Settings (selected)…", self)
        act_upload_settings.triggered.connect(self.open_upload_settings)
        m_tools.addAction(act_upload_settings)

        act_board = QAction("Open Board (Kanban)…", self)
        act_board.triggered.connect(self.open_board)
        m_tools.addAction(act_board)

        act_export = QAction("Export ZIP (selected)", self)
        act_export.triggered.connect(self.export_selected_zip)
        m_tools.addAction(act_export)

        act_export_all = QAction("Export ZIP (all READY)", self)
        act_export_all.triggered.connect(self.export_all_ready)
        m_tools.addAction(act_export_all)

        act_watch = QAction("Start Watch-Folder", self)
        act_watch.triggered.connect(self.start_watch_folder)
        m_tools.addAction(act_watch)

        act_mba = QAction("Run MBA Upload (stub) (selected)", self)
        act_mba.triggered.connect(self.run_mba_selected)
        m_tools.addAction(act_mba)

        act_mba_bulk = QAction("Run MBA Upload (stub) (selected ALL)", self)
        act_mba_bulk.triggered.connect(self.run_mba_selected_bulk)
        m_tools.addAction(act_mba_bulk)

        act_dryrun = QAction("Dry-run Upload (selected)", self)
        act_dryrun.triggered.connect(self.dry_run_selected)
        m_tools.addAction(act_dryrun)

        act_dryrun_bulk = QAction("Dry-run Upload (selected ALL)", self)
        act_dryrun_bulk.triggered.connect(self.dry_run_selected_bulk)
        m_tools.addAction(act_dryrun_bulk)

        act_done = QAction("Mark DONE (selected)", self)
        act_done.triggered.connect(self.mark_done_selected)
        m_tools.addAction(act_done)

        root = QWidget()
        layout = QHBoxLayout(root)
        self.setCentralWidget(root)

        # left
        left = QVBoxLayout()
        left.addWidget(QLabel("Design-Grid"))

        # filter row
        filter_row = QHBoxLayout()
        self.in_search = QLineEdit()
        self.in_search.setPlaceholderText("Suche (Titel / Dateiname / ID)…")
        self.cb_status = QComboBox()
        self.cb_status.addItems(["all", "ready", "error", "draft", "done"])
        filter_row.addWidget(self.in_search, 3)
        filter_row.addWidget(self.cb_status, 1)
        left.addLayout(filter_row)

        self.model = DesignListModel([])
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        self.list = QListView()
        self.list.setModel(self.proxy)
        self.list.setItemDelegate(DesignCardDelegate())
        self.list.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        self.list.setUniformItemSizes(True)
        self.list.doubleClicked.connect(lambda _idx: self.edit_selected())
        self.list.selectionModel().selectionChanged.connect(lambda *_: self._on_select())
        left.addWidget(self.list)

        self.in_search.textChanged.connect(lambda _t: self._apply_filter())
        self.cb_status.currentTextChanged.connect(lambda _t: self._apply_filter())

        btns = QHBoxLayout()
        self.btn_import = QPushButton("Import…")
        self.btn_edit = QPushButton("Edit")
        self.btn_export_sel = QPushButton("Export sel.")
        self.btn_done = QPushButton("Done")
        self.btn_import.clicked.connect(self.import_designs)
        self.btn_edit.clicked.connect(self.edit_selected)
        self.btn_export_sel.clicked.connect(self.export_selected_bulk)
        self.btn_done.clicked.connect(self.mark_done_selected)
        btns.addWidget(self.btn_import)
        btns.addWidget(self.btn_edit)
        btns.addWidget(self.btn_export_sel)
        btns.addWidget(self.btn_done)
        left.addLayout(btns)

        # right
        right = QVBoxLayout()
        self.preview = QLabel("Vorschau")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(420)
        self.preview.setStyleSheet("border: 1px solid #333;")
        self.detail = QLabel("—")
        self.detail.setWordWrap(True)
        right.addWidget(self.preview)
        right.addWidget(self.detail)
        right.addStretch(1)

        left_wrap = QWidget(); left_wrap.setLayout(left)
        right_wrap = QWidget(); right_wrap.setLayout(right)
        layout.addWidget(left_wrap, 2)
        layout.addWidget(right_wrap, 3)

        paths = default_paths()
        self.logger = AppLogger(paths.base / "logs" / "app.log")
        self.log_dock = LogDock(self)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.log_dock)

        self.queue = UploadQueue()
        self.watch_thread: WatchFolderThread | None = None
        self.refresh()
        self._log("INFO", "App started")

    def refresh(self):
        jobs = self.repo.list()
        self.model.set_items(jobs)
        self._apply_filter()

        if self.proxy.rowCount() > 0:
            self.list.setCurrentIndex(self.proxy.index(0, 0))
            self._on_select()

    def _apply_filter(self):
        query = (self.in_search.text() or "").strip().lower()
        status = (self.cb_status.currentText() or "all").strip().lower()

        def accept(row: int) -> bool:
            j = self.model.job_at(row)
            if not j:
                return False
            if status != "all" and j.status != status:
                return False
            if not query:
                return True
            hay = f"{j.id} {Path(j.image_path).name} {j.title}"
            return query in hay.lower()

        # Qt proxy filter is regex-based; easiest is to implement via filterAcceptsRow by subclass,
        # but keep it minimal: we rebuild a text filter that likely matches the query.
        # We still enforce status via a dynamic property in DisplayRole string.
        if query:
            self.proxy.setFilterFixedString(query)
            self.proxy.setFilterRole(Qt.ItemDataRole.DisplayRole)
        else:
            self.proxy.setFilterFixedString("")

        # status filter: fallback by hiding non-matching rows via a brute-force approach
        # (hideRows on the view).
        for r in range(self.model.rowCount()):
            src_idx = self.model.index(r)
            proxy_idx = self.proxy.mapFromSource(src_idx)
            if not proxy_idx.isValid():
                continue
            self.list.setRowHidden(proxy_idx.row(), not accept(r))

    def _current_job_id(self) -> int | None:
        idx = self.list.currentIndex()
        if not idx.isValid():
            return None
        # map proxy -> source
        src = self.proxy.mapToSource(idx)
        if not src.isValid():
            return None
        job = self.model.job_at(src.row())
        return job.id if job else None

    def _selected_job_ids(self) -> list[int]:
        ids: list[int] = []
        for idx in self.list.selectionModel().selectedIndexes():
            src = self.proxy.mapToSource(idx)
            job = self.model.job_at(src.row()) if src.isValid() else None
            if job:
                ids.append(job.id)
        # de-dup
        return sorted(set(ids))

    def _on_select(self):
        job_id = self._current_job_id()
        if job_id is None:
            self.detail.setText("—")
            self.preview.setText("Vorschau")
            self.preview.setPixmap(QPixmap())
            return

        job = self.repo.get(job_id)
        if not job:
            return

        p = Path(job.image_path)
        if p.exists():
            pix = QPixmap(str(p))
            if not pix.isNull():
                pix = pix.scaled(QSize(560, 560), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.preview.setPixmap(pix)

        self.detail.setText(
            f"ID: {job.id}\nStatus: {job.status}\nErrors: {len(job.validation.errors)}\nWarnings: {len(job.validation.warnings)}\n\n"
            f"Title: {job.title}\nBrand: {job.brand}\n\nKeywords: {', '.join(job.keywords)}"
        )

    def import_designs(self):
        files, _ = QFileDialog.getOpenFileNames(self, "PNG auswählen", "", "Images (*.png)")
        if not files:
            return
        for f in files:
            self.repo.create(f)
        self.refresh()

    def import_zip(self):
        zips, _ = QFileDialog.getOpenFileNames(self, "ZIP auswählen", "", "ZIP (*.zip)")
        if not zips:
            return

        paths = default_paths()
        assets_dir = paths.base / "imported_assets"

        imported = 0
        for z in zips:
            try:
                res = extract_biggest_png(Path(z), assets_dir)
                self.repo.create(res.extracted_png)
                imported += 1
                self._log("INFO", f"ZIP import: {z} -> {res.picked_member}")
            except Exception as e:  # noqa: BLE001
                self._log("ERROR", f"ZIP import failed: {z}: {e}")

        self.refresh()
        QMessageBox.information(self, "ZIP Import", f"Importiert: {imported}/{len(zips)}")

    def export_excel(self):
        paths = default_paths()
        project_dir = paths.base / "excel_export"
        out_xlsx = project_dir / "export.xlsx"

        jobs = self.repo.list()
        uploads = self.uploads.list_for_jobs([j.id for j in jobs], limit_per_job=10)
        cols = self.board.list_columns()
        cards = self.board.list_cards()
        try:
            export_excel_with_thumbs(
                jobs,
                project_dir=project_dir,
                out_xlsx=out_xlsx,
                uploads=uploads,
                board_columns=cols,
                board_cards=cards,
            )
            QMessageBox.information(self, "Excel Export", f"Exportiert:\n{out_xlsx}\n\nAssets/Thumbs liegen in:\n{project_dir}")
        except Exception as e:  # noqa: BLE001
            self._log("ERROR", f"Excel export failed: {e}")
            QMessageBox.warning(self, "Excel Export", f"Fehler:\n{e}")

    def export_excel_bundle_zip(self):
        paths = default_paths()
        out_zip = paths.base / "excel_export" / "export_bundle.zip"
        jobs = self.repo.list()
        try:
            export_excel_bundle_zip(jobs, out_zip=out_zip, bundle_name="export_bundle")
            QMessageBox.information(self, "Excel Bundle", f"Exportiert:\n{out_zip}")
        except Exception as e:  # noqa: BLE001
            self._log("ERROR", f"Excel bundle export failed: {e}")
            QMessageBox.warning(self, "Excel Bundle", f"Fehler:\n{e}")

    def edit_selected(self):
        job_id = self._current_job_id()
        if job_id is None:
            return
        job = self.repo.get(job_id)
        if not job:
            return

        dlg = MetadataEditor(job, self)
        if dlg.exec():
            updated = dlg.get_job()
            saved = self.repo.save(updated)
            if saved.validation.errors:
                QMessageBox.warning(self, "Validator", "Fehler:\n- " + "\n- ".join(saved.validation.errors))
            self.refresh()

    def open_settings(self):
        SettingsDialog(self).exec()

    def open_upload_settings(self):
        job_id = self._current_job_id()
        if job_id is None:
            QMessageBox.information(self, "Upload Settings", "Kein Job ausgewählt")
            return
        job = self.repo.get(job_id)
        if not job:
            return

        dlg = UploadSettingsDialog(job, self)
        if dlg.exec():
            self.repo.save(dlg.job)
            self.refresh()

    def open_board(self):
        if self._board_win is None:
            self._board_win = BoardWindow(self.board)
        self._board_win.show()
        self._board_win.raise_()
        self._board_win.activateWindow()

    def export_selected_zip(self):
        job_id = self._current_job_id()
        if job_id is None:
            QMessageBox.information(self, "Export", "Kein Job ausgewählt")
            return
        job = self.repo.get(job_id)
        if not job:
            return
        if job.status != "ready":
            QMessageBox.warning(self, "Export", "Job ist nicht READY. Bitte Validator-Fehler beheben.")
            return

        paths = default_paths()
        out = paths.exports_dir / f"job_{job.id}.zip"
        export_job_zip(job, out)
        QMessageBox.information(self, "Export", f"Exportiert:\n{out}")

    def export_all_ready(self):
        paths = default_paths()
        paths.exports_dir.mkdir(parents=True, exist_ok=True)
        jobs = [j for j in self.repo.list() if j.status == "ready"]
        if not jobs:
            QMessageBox.information(self, "Export", "Keine READY Jobs gefunden")
            return

        count = 0
        for j in jobs:
            out = paths.exports_dir / f"job_{j.id}.zip"
            export_job_zip(j, out)
            count += 1

        QMessageBox.information(self, "Export", f"Exportiert {count} Jobs nach:\n{paths.exports_dir}")

    def export_selected_bulk(self):
        ids = self._selected_job_ids()
        if not ids:
            QMessageBox.information(self, "Export", "Keine Auswahl")
            return

        paths = default_paths()
        paths.exports_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        skipped = 0
        for job_id in ids:
            job = self.repo.get(job_id)
            if not job:
                continue
            if job.status != "ready":
                skipped += 1
                continue
            out = paths.exports_dir / f"job_{job.id}.zip"
            export_job_zip(job, out)
            count += 1

        QMessageBox.information(self, "Export", f"Exportiert {count} READY Jobs (skipped {skipped}) nach:\n{paths.exports_dir}")

    def start_watch_folder(self):
        if self.watch_thread and self.watch_thread.isRunning():
            QMessageBox.information(self, "Watch-Folder", "Watch-Folder läuft bereits")
            return

        folder = default_watch_folder()
        self.watch_thread = WatchFolderThread(folder)
        self.watch_thread.signals.status.connect(lambda msg: self._show_status(msg))
        self.watch_thread.signals.found.connect(self._watch_found)
        self.watch_thread.start()
        self._log("INFO", f"Watch-Folder started: {folder}")
        QMessageBox.information(self, "Watch-Folder", f"Watch-Folder gestartet:\n{folder}\n\nLege PNGs dort ab, sie werden als Jobs importiert.")

    def _watch_found(self, ev):  # noqa: ANN001
        try:
            self.repo.create(ev.path)
            self.refresh()
            self._show_status(f"Imported from watch-folder: {ev.path}")
        except Exception as e:  # noqa: BLE001
            self._log("ERROR", f"Watch import error: {e}")
            self._show_status(f"Watch import error: {e}")

    def run_mba_selected(self):
        job_id = self._current_job_id()
        if job_id is None:
            QMessageBox.information(self, "MBA", "Kein Job ausgewählt")
            return
        job = self.repo.get(job_id)
        if not job:
            return

        if job.status != "ready":
            QMessageBox.warning(self, "MBA", "Job ist nicht READY. Bitte Validator-Fehler beheben.")
            return

        self.uploads.add(job.id, "mba_stub", "queued", "queued")
        task = MBARunTask(job, headless=False)
        task.signals.progress.connect(lambda jid, msg: self._show_status(f"MBA #{jid}: {msg}"))
        task.signals.finished.connect(self._mba_finished)
        self.queue.submit(task)
        self._show_status(f"MBA #{job.id}: queued")

    def run_mba_selected_bulk(self):
        ids = self._selected_job_ids()
        if not ids:
            QMessageBox.information(self, "MBA", "Keine Auswahl")
            return

        queued = 0
        skipped = 0
        for job_id in ids:
            job = self.repo.get(job_id)
            if not job:
                continue
            if job.status != "ready":
                skipped += 1
                continue
            self.uploads.add(job.id, "mba_stub", "queued", "queued")
            task = MBARunTask(job, headless=False)
            task.signals.progress.connect(lambda jid, msg: self._show_status(f"MBA #{jid}: {msg}"))
            task.signals.finished.connect(self._mba_finished)
            self.queue.submit(task)
            queued += 1

        QMessageBox.information(self, "MBA", f"Queued: {queued} (skipped {skipped})")

    def _mba_finished(self, res):  # noqa: ANN001
        self.uploads.add(res.job_id, "mba_stub", "ok" if res.ok else "fail", res.message)
        if res.ok:
            QMessageBox.information(self, "MBA", f"Job #{res.job_id}: OK\n{res.message}")
        else:
            QMessageBox.warning(self, "MBA", f"Job #{res.job_id}: FAIL\n{res.message}")
        self._show_status(f"MBA #{res.job_id}: {res.message}")

    def dry_run_selected(self):
        job_id = self._current_job_id()
        if job_id is None:
            QMessageBox.information(self, "Dry-run", "Kein Job ausgewählt")
            return
        job = self.repo.get(job_id)
        if not job:
            return

        if job.status != "ready":
            QMessageBox.warning(self, "Dry-run", "Job ist nicht READY. Bitte Validator-Fehler beheben.")
            return

        self.uploads.add(job.id, "dryrun", "queued", "queued")
        task = UploadTask(job, headless=False)
        task.signals.progress.connect(lambda jid, msg: self._show_status(f"#{jid}: {msg}"))
        task.signals.finished.connect(self._dryrun_finished)
        self.queue.submit(task)
        self._show_status(f"#{job.id}: queued")

    def dry_run_selected_bulk(self):
        ids = self._selected_job_ids()
        if not ids:
            QMessageBox.information(self, "Dry-run", "Keine Auswahl")
            return

        queued = 0
        skipped = 0
        for job_id in ids:
            job = self.repo.get(job_id)
            if not job:
                continue
            if job.status != "ready":
                skipped += 1
                continue
            self.uploads.add(job.id, "dryrun", "queued", "queued")
            task = UploadTask(job, headless=False)
            task.signals.progress.connect(lambda jid, msg: self._show_status(f"#{jid}: {msg}"))
            task.signals.finished.connect(self._dryrun_finished)
            self.queue.submit(task)
            queued += 1

        QMessageBox.information(self, "Dry-run", f"Queued: {queued} (skipped {skipped})")

    def mark_done_selected(self):
        ids = self._selected_job_ids()
        if not ids:
            QMessageBox.information(self, "Done", "Keine Auswahl")
            return

        changed = 0
        for job_id in ids:
            job = self.repo.get(job_id)
            if not job:
                continue
            job.status = "done"
            self.repo.save(job)
            changed += 1

        self.refresh()
        QMessageBox.information(self, "Done", f"Markiert als DONE: {changed}")

    def _log(self, level: str, msg: str):
        line = self.logger.write(level, msg)
        self.log_dock.append(f"{line.ts} [{line.level}] {line.msg}")

    def _show_status(self, msg: str):
        self.statusBar().showMessage(msg, 8000)
        self._log("INFO", msg)

    def _dryrun_finished(self, res):  # noqa: ANN001
        self.uploads.add(res.job_id, "dryrun", "ok" if res.ok else "fail", res.message)
        if res.ok:
            QMessageBox.information(self, "Dry-run", f"Job #{res.job_id}: OK")
        else:
            QMessageBox.warning(self, "Dry-run", f"Job #{res.job_id}: FAIL\n{res.message}")
        self._show_status(f"#{res.job_id}: {res.message}")
