from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap
from PyQt6.QtWidgets import QStyledItemDelegate


ROLE_META_JSON = int(Qt.ItemDataRole.UserRole) + 10


class ConceptCardDelegate(QStyledItemDelegate):
    """Renders concept cards as image+badges (like a card), for Prompts/Concepts column."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pix_cache: dict[str, QPixmap] = {}

    def sizeHint(self, option, index):  # noqa: ANN001
        return QSize(220, 220)

    def _pix(self, path: str) -> QPixmap | None:
        if not path:
            return None
        p = str(path)
        if p in self._pix_cache:
            return self._pix_cache[p]
        fp = Path(p)
        if not fp.exists():
            return None
        pix = QPixmap(p)
        if pix.isNull():
            return None
        self._pix_cache[p] = pix
        return pix

    def paint(self, painter: QPainter, option, index):  # noqa: ANN001
        painter.save()

        rect: QRect = option.rect
        selected = bool(option.state & QStyledItemDelegate.StateFlag.State_Selected)

        # background
        bg = QColor(20, 26, 38)
        if selected:
            bg = QColor(40, 60, 90)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 10, 10)

        # load meta
        meta_json = index.data(ROLE_META_JSON)
        meta = {}
        if meta_json:
            try:
                meta = json.loads(str(meta_json))
            except Exception:
                meta = {}

        title = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        label = str(meta.get("label", "Normal"))
        stats = str(meta.get("stats", ""))
        tags = meta.get("tags", []) or []
        tags_txt = ", ".join([str(x) for x in tags if x])
        thumb_path = str(meta.get("thumb_path", ""))

        pad = 10
        inner = rect.adjusted(pad, pad, -pad, -pad)

        # image area
        img_h = 120
        img_rect = QRect(inner.left(), inner.top(), inner.width(), img_h)
        pix = self._pix(thumb_path)
        painter.setBrush(QColor(10, 12, 18))
        painter.drawRoundedRect(img_rect, 8, 8)
        if pix is not None:
            scaled = pix.scaled(img_rect.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            x = img_rect.left() + (img_rect.width() - scaled.width()) // 2
            y = img_rect.top() + (img_rect.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)

        # text area
        text_rect = QRect(inner.left(), inner.top() + img_h + 8, inner.width(), inner.height() - img_h - 8)

        # fonts
        f_title = QFont(option.font)
        f_title.setBold(True)
        f_small = QFont(option.font)
        f_small.setPointSize(max(8, option.font.pointSize() - 1))

        painter.setPen(QColor(232, 237, 247))
        painter.setFont(f_title)
        fm = QFontMetrics(f_title)
        title_el = fm.elidedText(title, Qt.TextElideMode.ElideRight, text_rect.width())
        painter.drawText(QRect(text_rect.left(), text_rect.top(), text_rect.width(), 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_el)

        painter.setFont(f_small)
        painter.setPen(QColor(167, 179, 201))
        painter.drawText(QRect(text_rect.left(), text_rect.top() + 22, text_rect.width(), 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{label}  {stats}".strip())

        painter.drawText(
            QRect(text_rect.left(), text_rect.top() + 40, text_rect.width(), 34),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            tags_txt,
        )

        painter.restore()
