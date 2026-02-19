from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QAction

from app.ui.concept_delegate import ConceptCardDelegate, ROLE_META_JSON
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QLineEdit, QPushButton, QTextEdit, QSplitter, QMessageBox, QComboBox, QMenu
)

from app.core.board_repo import BoardRepo
from app.core.research_repo import ResearchRepo
from app.core.settings import default_paths
from app.workers.research_worker import ResearchTask
from app.core.logging import AppLogger
from PyQt6.QtCore import QThreadPool
from app.core.product_types import PRODUCT_TYPES
from app.ui.multiselect_combo import MultiSelectComboBox
from app.workers.ideogram_worker import IdeogramTask

import json
from pathlib import Path


@dataclass
class CardRef:
    card_id: int
    column_id: int


class BoardWindow(QMainWindow):
    def __init__(self, repo: BoardRepo):
        super().__init__()
        self.repo = repo
        self.setWindowTitle("Board (Kanban) — MVP")
        self.resize(1400, 800)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)

        paths = default_paths()
        self.logger = AppLogger(paths.base / "logs" / "board.log")
        self.research = ResearchRepo(repo.db)

        top = QHBoxLayout()
        self.in_new = QLineEdit()
        self.in_new.setPlaceholderText("Neue Karte (z.B. Teacher)… Enter")
        self.btn_add = QPushButton("Add")
        self.btn_add.clicked.connect(self.add_card)
        self.in_new.returnPressed.connect(self.add_card)

        self.btn_research = QPushButton("Run Research")
        self.btn_research.clicked.connect(self.run_research_selected)

        self.btn_generate = QPushButton("Generate (selected)")
        self.btn_generate.clicked.connect(self.generate_selected)

        self.btn_generate_designs = QPushButton("Move → Designs & Generate")
        self.btn_generate_designs.clicked.connect(self.move_selected_to_designs_and_generate)

        top.addWidget(self.in_new, 3)
        top.addWidget(self.btn_add, 1)
        top.addWidget(self.btn_research, 1)
        top.addWidget(self.btn_generate, 1)
        top.addWidget(self.btn_generate_designs, 1)
        outer.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter, 1)

        # columns area
        cols_widget = QWidget()
        cols_layout = QHBoxLayout(cols_widget)
        cols_layout.setSpacing(10)
        cols_layout.setContentsMargins(0, 0, 0, 0)

        self.columns = self.repo.list_columns()
        self.lists: dict[int, QListWidget] = {}

        self._concept_delegate = ConceptCardDelegate(self)

        for col in self.columns:
            wrap = QWidget()
            v = QVBoxLayout(wrap)
            v.addWidget(QLabel(col.name))
            lw = QListWidget()
            lw.setDragEnabled(True)
            lw.setAcceptDrops(True)
            lw.setDefaultDropAction(Qt.DropAction.MoveAction)
            lw.setDragDropMode(QListWidget.DragDropMode.DragDrop)
            lw.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
            lw.itemClicked.connect(self._select_card)

            # context menu
            lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            lw.customContextMenuRequested.connect(self._on_context_menu)

            # Context menu on all columns (reliable move actions)
            lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            lw.customContextMenuRequested.connect(lambda _pos, cid=col.id: self._open_card_context_menu(cid, _pos))

            # Pretty concept cards / previews
            if col.name in ("Prompts/Concepts", "Designs"):
                lw.setItemDelegate(self._concept_delegate)
                lw.setSpacing(10)

            v.addWidget(lw, 1)
            cols_layout.addWidget(wrap, 1)
            self.lists[col.id] = lw

        cols_layout.addStretch(1)
        splitter.addWidget(cols_widget)

        # detail editor
        detail = QWidget()
        dv = QVBoxLayout(detail)
        dv.addWidget(QLabel("Card Details"))
        self.in_title = QLineEdit()

        self.cb_variants = QComboBox()
        self.cb_variants.addItems(["1", "2", "3", "4"])

        self.cb_bg = QComboBox()
        self.cb_bg.addItems(["auto", "dark (black bg)", "light (white bg)"])

        dv.addWidget(QLabel("Products"))
        self.cb_products = MultiSelectComboBox(placeholder="Select products…")
        for label, key, _suffix in PRODUCT_TYPES:
            self.cb_products.add_check_item(f"{label} ({key})", key)
        dv.addWidget(self.cb_products)

        self.in_notes = QTextEdit()
        self.btn_save = QPushButton("Save")
        self.btn_save.clicked.connect(self.save_card)

        # research gallery
        dv.addWidget(self.in_title)
        dv.addWidget(QLabel("Ideogram variants (1–4)"))
        dv.addWidget(self.cb_variants)
        dv.addWidget(QLabel("Background mode"))
        dv.addWidget(self.cb_bg)
        dv.addWidget(self.in_notes, 1)

        dv.addWidget(QLabel("Research Items"))
        self.cb_research_product = QComboBox()
        self.cb_research_product.currentIndexChanged.connect(self._reload_research_gallery)
        dv.addWidget(self.cb_research_product)

        self.lw_research = QListWidget()
        self.lw_research.setViewMode(QListWidget.ViewMode.IconMode)
        self.lw_research.setIconSize(QSize(160, 160))
        self.lw_research.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.lw_research.setMovement(QListWidget.Movement.Static)
        self.lw_research.setWrapping(True)
        self.lw_research.setWordWrap(True)
        self.lw_research.setSpacing(8)
        dv.addWidget(self.lw_research, 2)

        dv.addWidget(self.btn_save)
        splitter.addWidget(detail)
        splitter.setSizes([1000, 400])

        self._selected: CardRef | None = None
        self._active_task: ResearchTask | None = None
        self.refresh()

        # hook drop events via viewportEvent
        for col_id, lw in self.lists.items():
            lw.model().rowsMoved.connect(lambda *_args, cid=col_id: self._on_moved(cid))
            lw.model().rowsInserted.connect(lambda *_args, cid=col_id: self._on_moved(cid))

    def _on_context_menu(self, pos):
        lw = self.sender()
        if not isinstance(lw, QListWidget):
            return
        item = lw.itemAt(pos)
        if not item:
            return

        # ensure this card is selected in our state
        self._select_card(item)

        menu = QMenu(self)
        act_move_gen = menu.addAction("Move to Designs & Generate")
        act_move_gen.triggered.connect(self._move_to_designs_and_generate)

        menu.exec(lw.mapToGlobal(pos))

    def _move_to_designs_and_generate(self):
        if not self._selected:
            return

        designs_col = self._column_id_by_name("Designs")
        if designs_col is None:
            QMessageBox.warning(self, "Move", "Column 'Designs' not found.")
            return

        # Move card in DB
        # We put it at the end (pos 999, repo handle it)
        self.repo.move_card(self._selected.card_id, designs_col, 999)

        # UI Refresh
        self.refresh()

        # Find the card again to start generation
        cards = self.repo.list_cards()
        card = next((x for x in cards if x.id == self._selected.card_id), None)
        if card:
            self._start_ideogram_for_card(card)

    def refresh(self):
        # clear
        for lw in self.lists.values():
            lw.clear()

        for col in self.columns:
            cards = self.repo.list_cards_by_column(col.id)
            lw = self.lists[col.id]
            for idx, c in enumerate(cards, start=1):
                # show rank within column, not global DB id
                it = QListWidgetItem(f"{idx}. {c.title}")
                it.setData(Qt.ItemDataRole.UserRole, c.id)
                it.setToolTip(f"Card ID: {c.id}")

                # attach concept meta for delegate
                notes = (c.notes or "").strip()
                if notes.startswith("CONCEPT_JSON:"):
                    try:
                        meta = json.loads(notes[len("CONCEPT_JSON:"):])
                        it.setData(ROLE_META_JSON, json.dumps(meta, ensure_ascii=False))
                        # delegate uses DisplayRole as title
                        it.setData(Qt.ItemDataRole.DisplayRole, c.title)
                    except Exception:
                        pass

                lw.addItem(it)

    def add_card(self):
        title = self.in_new.text().strip()
        if not title:
            return
        self.repo.create_card(title)
        self.in_new.setText("")
        self.refresh()

    def _select_card(self, item: QListWidgetItem):
        card_id = int(item.data(Qt.ItemDataRole.UserRole))
        # find card
        cards = self.repo.list_cards()
        c = next((x for x in cards if x.id == card_id), None)
        if not c:
            return
        self._selected = CardRef(card_id=c.id, column_id=c.column_id)
        self.in_title.setText(c.title)
        self.cb_variants.setCurrentText(str(getattr(c, 'ideogram_variants', 4)))
        bg = getattr(c, 'bg_mode', 'auto')
        if bg == 'dark':
            self.cb_bg.setCurrentIndex(1)
        elif bg == 'light':
            self.cb_bg.setCurrentIndex(2)
        else:
            self.cb_bg.setCurrentIndex(0)
        # products
        self.cb_products.set_checked_data(getattr(c, 'product_types', []) or [])

        self.in_notes.setPlainText(c.notes)

        # research gallery
        self._populate_research_product_combo()
        self._reload_research_gallery()

    def _populate_research_product_combo(self):
        self.cb_research_product.blockSignals(True)
        try:
            current = self.cb_research_product.currentText()
            self.cb_research_product.clear()
            keys = []
            if self._selected:
                card = next((c for c in self.repo.list_cards() if c.id == self._selected.card_id), None)
                if card:
                    keys = list(getattr(card, 'product_types', []) or [])
            # fallback: show at least TSHIRT_STANDARD
            if not keys:
                keys = ["TSHIRT_STANDARD"]
            for k in keys:
                self.cb_research_product.addItem(k)
            # restore selection
            if current:
                idx = self.cb_research_product.findText(current)
                if idx >= 0:
                    self.cb_research_product.setCurrentIndex(idx)
        finally:
            self.cb_research_product.blockSignals(False)

    def _items_json_path(self) -> Path | None:
        if not self._selected:
            return None
        card_id = self._selected.card_id
        product_key = self.cb_research_product.currentText().strip() or "TSHIRT_STANDARD"
        base = Path.home() / ".local/share/mba_uploader_assist/cards" / f"card_{card_id}" / "research" / "amazon" / product_key
        p = base / "items.json"
        return p if p.exists() else None

    def _reload_research_gallery(self):
        self.lw_research.clear()
        p = self._items_json_path()
        if not p:
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return

        items = data.get("items", []) or []
        for it in items:
            thumb_path = str(it.get("thumb_path", ""))
            title = str(it.get("title", ""))
            price = it.get("price", None)
            rating = it.get("rating", None)
            reviews = it.get("reviews", None)
            label = str(it.get("label", "Normal"))
            tags = it.get("tags", []) or []

            stats = []
            if price is not None:
                stats.append(f"${price:.2f}")
            if rating is not None:
                stats.append(f"★{rating}")
            if reviews is not None:
                stats.append(f"({reviews})")
            stats_txt = " ".join(stats)
            kw_txt = ", ".join([str(x) for x in tags if x])

            text = f"{label}\n{stats_txt}\n{kw_txt}".strip()
            li = QListWidgetItem(text)
            if thumb_path and Path(thumb_path).exists():
                li.setIcon(QIcon(thumb_path))
            li.setToolTip(title)
            self.lw_research.addItem(li)

    def _column_id_by_name(self, name: str) -> int | None:
        for c in self.columns:
            if c.name.strip().lower() == name.strip().lower():
                return c.id
        return None

    def _create_concept_cards(self, card_id: int) -> None:
        # create one concept card per research item (per selected product type)
        prompts_col = self._column_id_by_name("Prompts/Concepts")
        if prompts_col is None:
            return

        base = Path.home() / ".local/share/mba_uploader_assist/cards" / f"card_{card_id}" / "research" / "amazon"
        if not base.exists():
            return

        created = 0
        for product_dir in sorted([p for p in base.iterdir() if p.is_dir()]):
            items_json = product_dir / "items.json"
            if not items_json.exists():
                continue
            try:
                data = json.loads(items_json.read_text(encoding="utf-8"))
            except Exception:
                continue
            for it in (data.get("items", []) or []):
                thumb = str(it.get("thumb_path", ""))
                title = str(it.get("title", ""))
                label = str(it.get("label", "Normal"))
                tags = it.get("tags", []) or []
                stats = []
                if it.get("price") is not None:
                    stats.append(f"${it['price']:.2f}")
                if it.get("rating") is not None:
                    stats.append(f"★{it['rating']}")
                if it.get("reviews") is not None:
                    stats.append(f"({it['reviews']})")

                short = (title[:60] + "…") if len(title) > 60 else title
                card_title = short or ", ".join([str(x) for x in tags if x]) or f"Concept {it.get('rank', '')}"

                meta = {
                    "kind": "concept",
                    "source_card_id": card_id,
                    "product_key": product_dir.name,
                    "rank": it.get("rank"),
                    "asin": it.get("asin"),
                    "url": it.get("url"),
                    "thumb_path": thumb,
                    "label": label,
                    "tags": tags,
                    "stats": " ".join(stats),
                    "generated": False,
                }
                notes = "CONCEPT_JSON:" + json.dumps(meta, ensure_ascii=False)
                self.repo.create_card(card_title, notes=notes, column_id=prompts_col, product_types=[product_dir.name])
                created += 1
                if created >= 20:
                    break
            if created >= 20:
                break

        if created:
            self.refresh()
            self._log(f"Created {created} concept cards for card #{card_id}")

    def _start_ideogram_for_card(self, card) -> None:  # noqa: ANN001
        notes = (card.notes or "").strip()
        if not notes.startswith("CONCEPT_JSON:"):
            QMessageBox.information(self, "Generate", "Bitte eine Concept Card auswählen.")
            return
        try:
            meta = json.loads(notes[len("CONCEPT_JSON:"):])
        except Exception:
            QMessageBox.warning(self, "Generate", "Concept JSON kaputt/ungültig")
            return
        if meta.get("generated") is True:
            QMessageBox.information(self, "Generate", "Already generated.")
            return

        tags = meta.get("tags", []) or []
        bg = getattr(card, 'bg_mode', 'auto')
        bg_txt = "isolated on white background, no shadows" if bg == "light" else ("isolated on black background, no shadows" if bg == "dark" else "isolated, no shadows")
        prompt = (
            f"t-shirt design, {', '.join([str(x) for x in tags if x])}, "
            f"clean vector art, bold typography, high contrast, {bg_txt}, "
            f"no people, no faces, no photographs"
        ).strip(', ')

        # NOTE: We originally used Ideogram's `character_reference_images` field.
        # That is great for portraits/characters, but for shirt thumbnails it often causes
        # Ideogram to generate random people. Until we add the correct *style/product* reference
        # mode, we default to text-only generation.
        reference = None

        out_dir = Path.home() / ".local/share/mba_uploader_assist/cards" / f"card_{card.id}" / "designs"
        out_dir.mkdir(parents=True, exist_ok=True)

        variants = int(getattr(card, 'ideogram_variants', 4) or 4)
        task = IdeogramTask(prompt=prompt, out_dir=out_dir, variants=variants, bg_mode=str(bg), reference_image=reference)
        task.signals.progress.connect(lambda msg, cid=card.id: self._log(f"Ideogram card #{cid}: {msg}"))

        def _done(res, card_id=card.id, title=card.title, variants=card.ideogram_variants, bg_mode=card.bg_mode, products=getattr(card, 'product_types', []) or [], meta=meta):  # noqa: ANN001
            if res.ok:
                meta['generated'] = True
                meta['generated_paths'] = res.out_paths
                new_notes = "CONCEPT_JSON:" + json.dumps(meta, ensure_ascii=False)
                self.repo.update_card(card_id, title, new_notes, variants, bg_mode, products)
                self._log(f"Ideogram done for card #{card_id}: {len(res.out_paths)}")
                QMessageBox.information(self, "Generate", f"OK: generated {len(res.out_paths)} images\n{out_dir}")
            else:
                self._log(f"Ideogram FAIL for card #{card_id}: {res.message}")
                QMessageBox.warning(self, "Generate", f"FAIL\n{res.message}")

        task.signals.finished.connect(_done)
        QThreadPool.globalInstance().start(task)

    def _auto_generate_for_designs_column(self) -> None:
        designs_col = self._column_id_by_name("Designs")
        if designs_col is None:
            return

        # find any concept cards in designs that are not generated yet
        cards = self.repo.list_cards_by_column(designs_col)
        for c in cards:
            notes = (c.notes or "").strip()
            if not notes.startswith("CONCEPT_JSON:"):
                continue
            try:
                meta = json.loads(notes[len("CONCEPT_JSON:"):])
            except Exception:
                continue
            if meta.get("generated") is True:
                continue

            self._start_ideogram_for_card(c)

    def generate_selected(self):
        if not self._selected:
            QMessageBox.information(self, "Generate", "Keine Karte ausgewählt")
            return
        card_id = self._selected.card_id
        card = next((c for c in self.repo.list_cards() if c.id == card_id), None)
        if not card:
            return
        self._start_ideogram_for_card(card)

    def move_selected_to_designs_and_generate(self):
        if not self._selected:
            QMessageBox.information(self, "Generate", "Keine Karte ausgewählt")
            return
        designs_col = self._column_id_by_name("Designs")
        if designs_col is None:
            return
        card_id = self._selected.card_id
        card = next((c for c in self.repo.list_cards() if c.id == card_id), None)
        if not card:
            return
        # move to end of Designs
        pos = len(self.repo.list_cards_by_column(designs_col))
        self.repo.move_card(card_id, designs_col, pos)
        self.refresh()
        # reselect
        self._selected = CardRef(card_id=card_id, column_id=designs_col)
        self._start_ideogram_for_card(card)

    def save_card(self):
        if not self._selected:
            return
        title = self.in_title.text().strip()
        notes = self.in_notes.toPlainText()
        variants = int(self.cb_variants.currentText() or "4")
        bg_idx = self.cb_bg.currentIndex()
        bg_mode = "auto" if bg_idx == 0 else ("dark" if bg_idx == 1 else "light")
        products = self.cb_products.checked_data()
        self.repo.update_card(self._selected.card_id, title, notes, variants, bg_mode, products)
        self.refresh()

    def _columns_sorted(self) -> list:
        # repo.list_columns() already returns ordered, but be defensive
        cols = list(self.columns or [])
        try:
            cols.sort(key=lambda c: int(getattr(c, 'position', 0)))
        except Exception:
            pass
        return cols

    def _move_card_to_column(self, card_id: int, target_column_id: int) -> None:
        pos = len(self.repo.list_cards_by_column(target_column_id))
        self.repo.move_card(card_id, target_column_id, pos)
        self.refresh()
        self._selected = CardRef(card_id=card_id, column_id=target_column_id)

    def _open_card_context_menu(self, column_id: int, pos):  # noqa: ANN001
        lw = self.lists.get(column_id)
        if not lw:
            return
        item = lw.itemAt(pos)
        if not item:
            return
        card_id = int(item.data(Qt.ItemDataRole.UserRole))
        card = next((c for c in self.repo.list_cards() if c.id == card_id), None)
        if not card:
            return

        from PyQt6.QtWidgets import QMenu
        m = QMenu(lw)

        # Move actions (reliable alternative to drag&drop)
        cols = self._columns_sorted()
        try:
            idx = next(i for i, c in enumerate(cols) if c.id == card.column_id)
        except Exception:
            idx = -1

        act_next = QAction("Move → Next column", lw)
        act_prev = QAction("Move → Previous column", lw)

        def _do_next():
            if 0 <= idx < len(cols) - 1:
                self._move_card_to_column(card_id, cols[idx + 1].id)

        def _do_prev():
            if idx > 0:
                self._move_card_to_column(card_id, cols[idx - 1].id)

        act_next.triggered.connect(_do_next)
        act_prev.triggered.connect(_do_prev)

        m.addAction(act_next)
        m.addAction(act_prev)
        m.addSeparator()

        # Ideogram actions
        act_gen = QAction("Generate (Ideogram)", lw)
        act_move_gen = QAction("Move → Designs & Generate", lw)

        def _do_gen():
            self._selected = CardRef(card_id=card_id, column_id=card.column_id)
            self._start_ideogram_for_card(card)

        def _do_move_gen():
            self._selected = CardRef(card_id=card_id, column_id=card.column_id)
            self.move_selected_to_designs_and_generate()

        act_gen.triggered.connect(_do_gen)
        act_move_gen.triggered.connect(_do_move_gen)

        m.addAction(act_gen)
        m.addAction(act_move_gen)
        m.addSeparator()

        # Move to specific column
        sub = QMenu("Move to…", lw)
        for ccol in cols:
            a = QAction(ccol.name, lw)
            a.triggered.connect(lambda _=False, tid=ccol.id: self._move_card_to_column(card_id, tid))
            sub.addAction(a)
        m.addMenu(sub)

        m.exec(lw.mapToGlobal(pos))

    def _on_moved(self, target_column_id: int):
        # naive: after any move, recompute positions in each column list
        for col_id, lw in self.lists.items():
            for i in range(lw.count()):
                it = lw.item(i)
                card_id = int(it.data(Qt.ItemDataRole.UserRole))
                self.repo.move_card(card_id, col_id, i)

        cols = {c.id: c.name for c in self.columns}
        # (we no longer auto-run research on move)
        if cols.get(target_column_id) == "Designs":
            self._auto_generate_for_designs_column()

    def _log(self, msg: str):
        self.logger.info(msg)

    def run_research_selected(self, auto: bool = False):
        if not self._selected:
            if not auto:
                QMessageBox.information(self, "Research", "Keine Karte ausgewählt")
            return

        card_id = self._selected.card_id
        cards = self.repo.list_cards()
        card = next((c for c in cards if c.id == card_id), None)
        if not card:
            return

        niche = card.title.strip()
        if not niche:
            QMessageBox.warning(self, "Research", "Card title ist leer")
            return

        # products selected
        product_keys = getattr(card, 'product_types', []) or []
        if not product_keys:
            QMessageBox.warning(self, "Research", "Keine Products ausgewählt")
            return

        paths = default_paths()
        base_out = paths.base / "cards" / f"card_{card_id}" / "research"
        base_out.mkdir(parents=True, exist_ok=True)

        self._log(f"Research start card #{card_id}: {niche} products={product_keys}")

        # Run Amazon research (async) per product
        for key in product_keys:
            suffix = ""
            for _label, k, sfx in PRODUCT_TYPES:
                if k == key:
                    suffix = sfx
                    break
            q = f"{niche} {suffix}".strip()
            out_dir = base_out / "amazon" / key
            out_dir.mkdir(parents=True, exist_ok=True)
            task = ResearchTask(card_id=card_id, query=q, out_dir=out_dir, headless=False)
            task.signals.progress.connect(lambda cid, msg, qq=q, kk=key: self._log(f"Research #{cid} [{kk}] ({qq}): {msg}"))
            task.signals.finished.connect(self._research_finished)
            QThreadPool.globalInstance().start(task)

        return

        # legacy single task
        # task = ResearchTask(card_id=card_id, query=niche, out_dir=base_out, headless=False)
        task.signals.progress.connect(lambda cid, msg: self._log(f"Research #{cid}: {msg}"))
        task.signals.finished.connect(self._research_finished)
        QThreadPool.globalInstance().start(task)
        self._active_task = task

    def _research_finished(self, res):  # noqa: ANN001
        if res.ok:
            QMessageBox.information(
                self,
                "Research",
                f"Card #{res.card_id}: OK ({res.hits} items)\nOutput: ~/.local/share/mba_uploader_assist/cards/card_{res.card_id}/research/",
            )
        else:
            QMessageBox.warning(self, "Research", f"Card #{res.card_id}: FAIL\n{res.message}")
        self._log(f"Research finished card #{res.card_id}: {res.message}")

        # create concept cards in Prompts/Concepts
        if res.ok:
            try:
                self._create_concept_cards(res.card_id)
            except Exception as e:
                self._log(f"Concept create failed: {e}")

        # refresh gallery if current selection matches
        try:
            if self._selected and self._selected.card_id == res.card_id:
                self._populate_research_product_combo()
                self._reload_research_gallery()
        except Exception:
            pass
