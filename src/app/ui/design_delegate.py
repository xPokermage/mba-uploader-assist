from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import QStyledItemDelegate, QStyle

from app.ui.design_model import DesignListModel


class DesignCardDelegate(QStyledItemDelegate):
    def __init__(self, thumb_size: QSize = QSize(160, 160)):
        super().__init__()
        self.thumb_size = thumb_size
        self.card_h = 210

    def sizeHint(self, option, index):  # noqa: ANN001
        return QSize(260, self.card_h)

    def paint(self, painter: QPainter, option, index):  # noqa: ANN001
        painter.save()

        rect = option.rect
        # PyQt6: selection state is a QStyle.StateFlag
        selected = bool(option.state & QStyle.StateFlag.State_Selected)

        bg = QColor(24, 29, 37) if not selected else QColor(35, 50, 70)
        border = QColor(40, 50, 63) if not selected else QColor(95, 211, 255)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(border)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 12, 12)

        # thumbnail
        img_path = index.data(DesignListModel.ROLE_IMAGE_PATH)
        p = Path(str(img_path))
        thumb_rect = QRect(rect.left() + 14, rect.top() + 14, self.thumb_size.width(), self.thumb_size.height())

        painter.setPen(QColor(60, 70, 85))
        painter.setBrush(QColor(10, 12, 16))
        painter.drawRoundedRect(thumb_rect, 10, 10)

        if p.exists():
            pix = QPixmap(str(p))
            if not pix.isNull():
                scaled = pix.scaled(self.thumb_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                x = thumb_rect.center().x() - scaled.width() // 2
                y = thumb_rect.center().y() - scaled.height() // 2
                painter.drawPixmap(x, y, scaled)

        # text
        job_id = index.data(DesignListModel.ROLE_JOB_ID)
        status = str(index.data(DesignListModel.ROLE_STATUS) or "draft").upper()
        title = str(index.data(DesignListModel.ROLE_TITLE) or "").strip() or "(ohne Titel)"
        errs = int(index.data(DesignListModel.ROLE_ERRORS) or 0)
        warns = int(index.data(DesignListModel.ROLE_WARNINGS) or 0)

        tx = rect.left() + 14 + self.thumb_size.width() + 14
        ty = rect.top() + 18

        painter.setPen(QColor(232, 238, 247))
        f = QFont()
        f.setPointSize(10)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(QRect(tx, ty, rect.width() - (tx - rect.left()) - 18, 22), Qt.AlignmentFlag.AlignLeft, f"#{job_id} • {status}")

        f2 = QFont()
        f2.setPointSize(9)
        f2.setBold(False)
        painter.setFont(f2)
        painter.setPen(QColor(142, 160, 181))
        painter.drawText(QRect(tx, ty + 26, rect.width() - (tx - rect.left()) - 18, 42), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
                         title[:80])

        # badges
        badge_y = ty + 78
        if errs:
            self._badge(painter, QRect(tx, badge_y, 60, 20), f"{errs} err", QColor(255, 107, 107))
        if warns:
            self._badge(painter, QRect(tx + (70 if errs else 0), badge_y, 70, 20), f"{warns} warn", QColor(255, 196, 64))

        painter.restore()

    def _badge(self, painter: QPainter, r: QRect, text: str, color: QColor):
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), 40))
        painter.drawRoundedRect(r, 10, 10)
        painter.setPen(color)
        f = painter.font()
        f.setPointSize(8)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()
