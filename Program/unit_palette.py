"""左侧棋子面板：按费用分组的六边形棋子网格（可滚动）。

每个棋子画成六边形、名称写在六边形内部：
- 单击 → 发出 unitClicked(棋子名)，主窗口放到棋盘第一个空位；
- 按住拖动 → QDrag（纯文本 MIME 传棋子名），可拖到棋盘指定格子。
"""
from __future__ import annotations

import math

from PySide6.QtCore import QMimeData, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDrag,
    QFont,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from data import Unit, format_unit_tooltip
from theme import cost_color, text_color_on

SQRT3 = math.sqrt(3)

HEX_RADIUS = 30.0  # 棋子六边形外接圆半径
HEX_GAP = 6.0  # 同组内相邻棋子之间的间距
GROUP_GAP = 14.0  # 费用组之间的间距
HEADER_HEIGHT = 26.0  # 组标题（"1费" 等）高度
PADDING = 10.0  # 画布内边距

UNIT_HOVER_BORDER = QColor("#ffd166")


class UnitPaletteWidget(QScrollArea):
    """可滚动的棋子选择面板（内部是自绘的六边形网格画布）。"""

    unitClicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._canvas = _PaletteCanvas(self)
        self._canvas.unitClicked.connect(self.unitClicked.emit)
        self.setWidget(self._canvas)

    def set_units(self, units: list[Unit], show_headers: bool = True) -> None:
        """设置要展示的棋子（按费用自动分组、升序排列）；show_headers=False 隐藏费用组标题。"""
        self._canvas.set_units(units, show_headers)

    # ---- 供主窗口/验证使用的只读信息 ----
    def unit_count(self) -> int:
        return self._canvas.unit_count()

    def headers_shown(self) -> bool:
        return self._canvas.show_headers()

    def group_costs(self) -> list[int]:
        return self._canvas.group_costs()

    def entries(self) -> list[tuple[Unit, float, float]]:
        """当前布局：[(棋子, 中心x, 中心y), ...]。"""
        return list(self._canvas._entries)


class _PaletteCanvas(QWidget):
    """自绘画布：按费用分组，组内把棋子六边形按网格排列。"""

    unitClicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self._groups: list[tuple[int, list[Unit]]] = []
        self._entries: list[tuple[Unit, float, float]] = []  # (棋子, 中心x, 中心y)
        self._header_ys: list[tuple[str, float]] = []
        self._show_headers = True  # 羁绊筛选时隐藏费用组标题
        self._hover_index: int | None = None
        self._press_index: int | None = None
        self._press_pos: QPointF | None = None

    # ---------- 数据 ----------

    def set_units(self, units: list[Unit], show_headers: bool = True) -> None:
        self._show_headers = show_headers
        groups: dict[int, list[Unit]] = {}
        for unit in units:
            groups.setdefault(unit.cost, []).append(unit)
        self._groups = sorted(groups.items())
        self._hover_index = None
        self._press_index = None
        self._press_pos = None
        self.setToolTip("")
        self._relayout()
        self.update()

    def unit_count(self) -> int:
        return len(self._entries)

    def group_costs(self) -> list[int]:
        return [cost for cost, _units in self._groups]

    def show_headers(self) -> bool:
        return self._show_headers

    # ---------- 布局 ----------

    def _relayout(self) -> None:
        hex_w = SQRT3 * HEX_RADIUS
        hex_h = 2.0 * HEX_RADIUS
        cell_w = hex_w + HEX_GAP
        cell_h = hex_h + HEX_GAP
        usable = max(self.width() - 2.0 * PADDING, cell_w)
        cols = max(1, int((usable + HEX_GAP) // cell_w))

        entries: list[tuple[Unit, float, float]] = []
        headers: list[tuple[str, float]] = []
        y = PADDING
        for cost, units in self._groups:
            if self._show_headers:
                headers.append((f"{cost}费", y))
                y += HEADER_HEIGHT
            for i, unit in enumerate(units):
                row, col = divmod(i, cols)
                cx = PADDING + hex_w / 2.0 + col * cell_w
                cy = y + HEX_RADIUS + row * cell_h
                entries.append((unit, cx, cy))
            rows = (len(units) + cols - 1) // cols
            y += rows * cell_h + GROUP_GAP

        self._entries = entries
        self._header_ys = headers
        total_h = int(math.ceil(y + PADDING))
        if total_h != self.minimumHeight():
            self.setMinimumHeight(total_h)

    def resizeEvent(self, event) -> None:
        self._relayout()
        super().resizeEvent(event)

    # ---------- 命中检测 ----------

    def _entry_at(self, x: float, y: float) -> int | None:
        r = HEX_RADIUS
        half_w = SQRT3 * r / 2.0
        for i, (_unit, cx, cy) in enumerate(self._entries):
            dx = abs(x - cx)
            dy = abs(y - cy)
            if dy > r or dx > half_w:
                continue
            if dy <= r / 2.0 or dx <= half_w * (r - dy) / (r / 2.0):
                return i
        return None

    # ---------- 绘制 ----------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), self.palette().window())

        header_font = QFont("Microsoft YaHei")
        header_font.setPixelSize(13)
        header_font.setBold(True)
        painter.setFont(header_font)
        painter.setPen(self.palette().windowText().color())
        for text, y in self._header_ys:
            painter.drawText(
                QRectF(PADDING, y, max(self.width() - 2 * PADDING, 1.0), HEADER_HEIGHT),
                Qt.AlignVCenter | Qt.AlignLeft,
                text,
            )

        hex_w = SQRT3 * HEX_RADIUS
        for i, (unit, cx, cy) in enumerate(self._entries):
            # 边框与填充同色（按费用取色，后续贴图用）
            fill = cost_color(unit.cost)
            painter.setBrush(QBrush(fill))
            if i == self._hover_index:
                painter.setPen(QPen(UNIT_HOVER_BORDER, 3))
            else:
                painter.setPen(QPen(fill, 1.5))
            painter.drawPath(self._hex_path(cx, cy))

            painter.setFont(self._font_for(unit.name))
            painter.setPen(text_color_on(fill))
            text_rect = QRectF(
                cx - hex_w / 2.0 + 2.0,
                cy - HEX_RADIUS * 0.65,
                hex_w - 4.0,
                HEX_RADIUS * 1.3,
            )
            painter.drawText(text_rect, Qt.AlignCenter | Qt.TextWrapAnywhere, unit.name)
        painter.end()

    @staticmethod
    def _font_for(name: str) -> QFont:
        font = QFont("Microsoft YaHei")
        n = len(name)
        if n <= 3:
            font.setPixelSize(14)
        elif n == 4:
            font.setPixelSize(11)  # 4 字能一行放下
        elif n <= 6:
            font.setPixelSize(10)
        else:
            font.setPixelSize(9)  # 长名（如 阿卡丽（真实伤害））两行放下
        return font

    @staticmethod
    def _hex_path(cx: float, cy: float) -> QPainterPath:
        path = QPainterPath()
        for i in range(6):
            angle = math.radians(60 * i - 90)
            x = cx + HEX_RADIUS * math.cos(angle)
            y = cy + HEX_RADIUS * math.sin(angle)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    # ---------- 鼠标交互：单击选中 / 拖拽到棋盘 ----------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            pos = event.position()
            idx = self._entry_at(pos.x(), pos.y())
            if idx is not None:
                self._press_index = idx
                self._press_pos = pos
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if (
            self._press_index is not None
            and self._press_pos is not None
            and event.buttons() & Qt.LeftButton
        ):
            moved = abs(pos.x() - self._press_pos.x()) + abs(pos.y() - self._press_pos.y())
            if moved >= QApplication.startDragDistance():
                idx = self._press_index
                self._press_index = None
                self._press_pos = None
                self._start_drag(self._entries[idx][0])
                return
        hover = self._entry_at(pos.x(), pos.y())
        if hover != self._hover_index:
            self._hover_index = hover
            # 悬停六边形 → tooltip 显示 名称 / 费用 / 羁绊
            if hover is None:
                self.setToolTip("")
            else:
                self.setToolTip(format_unit_tooltip(self._entries[hover][0]))
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and self._press_index is not None:
            idx = self._entry_at(event.position().x(), event.position().y())
            if idx == self._press_index:
                self.unitClicked.emit(self._entries[idx][0].name)
            self._press_index = None
            self._press_pos = None
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_index is not None:
            self._hover_index = None
            self.update()
        self.setToolTip("")
        super().leaveEvent(event)

    def _start_drag(self, unit: Unit) -> None:
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(unit.name)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)
