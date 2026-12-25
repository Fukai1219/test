"""仓库页面：展示保存的阵容条目。

每条条目预览只取「第三阶段」棋盘上的棋子，由左向右横向罗列，
排序优先级：星级数 > 费用数（都从高到低）。点击条目 emit entryClicked(条目 id)。
"""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from board_widget import STAR_COLORS
from theme import cost_color, text_color_on

PREVIEW_RADIUS = 26.0
PREVIEW_GAP = 8.0
SQRT3 = math.sqrt(3.0)

ITEM_BUTTON_STYLE = (
    "QPushButton { background: #2e3642; color: #e6edf3; border: 1px solid #4a5568;"
    " border-radius: 6px; padding: 4px 12px; font-size: 12px; }"
    "QPushButton:hover { border-color: #ffd166; }"
)
ITEM_DELETE_STYLE = (
    "QPushButton { background: #3a2a2a; color: #ffb3b3; border: 1px solid #6b3a3a;"
    " border-radius: 6px; padding: 4px 12px; font-size: 12px; }"
    "QPushButton:hover { border-color: #ff6b6b; }"
)


def stage3_preview_units(lineup: dict, costs: dict[str, int]) -> list[dict]:
    """条目预览用棋子：只取第三阶段棋盘，按 星级数 > 费用数 从高到低排列。"""
    boards = lineup.get("boards") or []
    if len(boards) < 3:
        return []
    units = list((boards[2] or {}).get("units", []))
    return sorted(
        units,
        key=lambda u: (
            -int(u.get("stars", 1)),
            -int(costs.get(str(u.get("name", "")), 0)),
            str(u.get("name", "")),
        ),
    )


class _PreviewCanvas(QWidget):
    """条目里的棋子预览：一排小六边形（按费用上色 + 星级）。"""

    def __init__(self, units: list[dict], costs: dict[str, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._units = units
        self._costs = costs
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        cell_w = SQRT3 * PREVIEW_RADIUS + PREVIEW_GAP
        self.setMinimumHeight(int(PREVIEW_RADIUS * 2 + 18))
        self.setMinimumWidth(max(1, int(cell_w * max(len(units), 1) + 12)))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        r = PREVIEW_RADIUS
        cy = self.height() / 2.0
        cx = SQRT3 * r / 2.0 + 6.0
        cell_w = SQRT3 * r + PREVIEW_GAP
        for unit in self._units:
            name = str(unit.get("name", ""))
            stars = max(1, min(4, int(unit.get("stars", 1))))
            fill = cost_color(self._costs.get(name))

            path = QPainterPath()
            for i in range(6):
                angle = math.radians(60 * i - 90)
                x = cx + r * math.cos(angle)
                y = cy + r * math.sin(angle)
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            path.closeSubpath()
            painter.setBrush(QBrush(fill))
            painter.setPen(QPen(fill, 1.5))
            painter.drawPath(path)

            font = QFont("Microsoft YaHei")
            n = len(name)
            if n <= 3:
                font.setPixelSize(13)
            elif n <= 4:
                font.setPixelSize(11)
            elif n <= 6:
                font.setPixelSize(9)
            else:
                font.setPixelSize(7)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(text_color_on(fill))
            painter.drawText(
                QRectF(cx - SQRT3 * r / 2 + 1, cy - r * 0.62, SQRT3 * r - 2, r * 0.74),
                Qt.AlignCenter | Qt.TextWrapAnywhere,
                name,
            )

            star_font = QFont("Microsoft YaHei")
            star_font.setPixelSize(11)
            star_font.setBold(True)
            painter.setFont(star_font)
            star_text = "★" * stars
            star_rect = QRectF(cx - SQRT3 * r / 2, cy + r * 0.14, SQRT3 * r, r * 0.58)
            painter.setPen(QColor("#0d1117"))
            painter.drawText(star_rect.translated(1.0, 1.0), Qt.AlignHCenter | Qt.AlignVCenter, star_text)
            painter.setPen(STAR_COLORS.get(stars, STAR_COLORS[1]))
            painter.drawText(star_rect, Qt.AlignHCenter | Qt.AlignVCenter, star_text)
            cx += cell_w
        painter.end()


class LineupItemWidget(QFrame):
    """仓库里的一条阵容条目（横向预览第三阶段棋子 + 右侧 分享/删除）；点击条目本体 emit clicked(id)。"""

    clicked = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, lineup: dict, costs: dict[str, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lineup = lineup
        self.lineup_id = str(lineup.get("id", ""))
        self.preview_units = stage3_preview_units(lineup, costs)
        self.setObjectName("lineupItem")
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            "QFrame#lineupItem { background: #21262d; border: 1px solid #3d444d; border-radius: 8px; }"
            "QFrame#lineupItem:hover { border-color: #ffd166; }"
        )

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(10)

        content = QVBoxLayout()
        content.setSpacing(4)
        title = QLabel(f"{lineup.get('name', '阵容')} · {lineup.get('saved_at', '')}")
        title.setStyleSheet("color: #9fb0c3; font-size: 12px;")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        content.addWidget(title)

        if self.preview_units:
            canvas = _PreviewCanvas(self.preview_units, costs)
            content.addWidget(canvas, 0, Qt.AlignLeft)
        else:
            empty = QLabel("（第三阶段棋盘为空）")
            empty.setStyleSheet("color: #8b949e; font-size: 12px;")
            empty.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            content.addWidget(empty)

        row.addLayout(content, 1)

        # 条目右侧：分享（暂不响应）/ 删除
        self.share_button = QPushButton("分享")
        self.share_button.setCursor(Qt.PointingHandCursor)
        self.share_button.setStyleSheet(ITEM_BUTTON_STYLE)
        self.delete_button = QPushButton("删除")
        self.delete_button.setCursor(Qt.PointingHandCursor)
        self.delete_button.setStyleSheet(ITEM_DELETE_STYLE)
        self.delete_button.clicked.connect(lambda: self.deleteRequested.emit(self.lineup_id))
        row.addWidget(self.share_button, 0, Qt.AlignTop)
        row.addWidget(self.delete_button, 0, Qt.AlignTop)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.lineup_id)
        super().mouseReleaseEvent(event)


class WarehousePage(QWidget):
    """仓库页面：顶部「返回编辑」+ 标题，下方纵向列出阵容条目。"""

    entryClicked = Signal(str)
    backToEditorRequested = Signal()
    entryDeleteRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._costs: dict[str, int] = {}
        self._items: list[LineupItemWidget] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        self.back_to_editor_button = QPushButton("← 返回编辑")
        self.back_to_editor_button.clicked.connect(self.backToEditorRequested.emit)
        top.addWidget(self.back_to_editor_button)
        self.title_label = QLabel("仓库")
        self.title_label.setStyleSheet("font-weight: 600; font-size: 15px;")
        top.addWidget(self.title_label)
        top.addStretch(1)
        root.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self._container)
        root.addWidget(self.scroll, 1)

        self.empty_label = QLabel("仓库还是空的——回到棋盘页点「保存」添加阵容")
        self.empty_label.setStyleSheet("color: #8b949e; font-size: 13px;")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

    def set_costs(self, costs: dict[str, int]) -> None:
        self._costs = dict(costs)

    def items(self) -> list[LineupItemWidget]:
        return list(self._items)

    def set_lineups(self, lineups: list[dict]) -> None:
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._items = []
        for lineup in lineups:
            widget = LineupItemWidget(lineup, self._costs)
            widget.clicked.connect(self.entryClicked.emit)
            widget.deleteRequested.connect(self.entryDeleteRequested.emit)
            self._list_layout.addWidget(widget)
            self._items.append(widget)
        self.title_label.setText(f"仓库（{len(lineups)} 套阵容）")
        self.empty_label.setVisible(not lineups)
