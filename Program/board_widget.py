"""棋盘组件：绘制 4×7 交错六边形棋盘，支持点击自动补位、拖拽放置、右键移除。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget

from board_geometry import HexLayout

BOARD_BG = QColor("#1c2128")
EMPTY_FILL = QColor("#2e3642")
EMPTY_BORDER = QColor("#566175")
UNIT_FILL = QColor("#3d6db5")
UNIT_BORDER = QColor("#a9cbff")
HOVER_BORDER = QColor("#ffd166")
TEXT_COLOR = QColor("#ffffff")

UNIT_HEX_SCALE = 0.86  # 棋子六边形相对格子六边形的内缩比例


class BoardWidget(QWidget):
    """模拟金铲铲棋盘。

    交互：
    - 左侧点击棋子 → 由 place_next() 自动放到棋盘第一个空位
      （第 0 行从左到右，满了换下一行，直到最后一行）；
    - 把左侧列表里的棋子拖到指定格子放下（纯文本 MIME 传棋子名）；
      已有棋子的格子不接受拖放，不会覆盖原棋子；
    - 右键点击棋盘上的棋子移除。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(560, 360)

        self._hex_layout: HexLayout | None = None
        self._placements: dict[tuple[int, int], str] = {}
        self._hover_cell: tuple[int, int] | None = None

    # ---------- 公开接口（主窗口 / 后续模块使用） ----------

    def place_unit(self, row: int, col: int, name: str) -> None:
        self._placements[(row, col)] = name
        self.update()

    def remove_unit(self, row: int, col: int) -> None:
        if self._placements.pop((row, col), None) is not None:
            self.update()

    def unit_at(self, row: int, col: int) -> str | None:
        return self._placements.get((row, col))

    def placements(self) -> dict[tuple[int, int], str]:
        """当前棋盘快照：{(row, col): 棋子名}（副本）。"""
        return dict(self._placements)

    def clear_units(self) -> None:
        self._placements.clear()
        self.update()

    def first_empty_cell(self) -> tuple[int, int] | None:
        """按行优先（第 0 行左→右，然后下一行……）返回第一个空位；棋盘满返回 None。"""
        layout = self.hex_layout()
        for row in range(layout.rows):
            for col in range(layout.cols):
                if (row, col) not in self._placements:
                    return row, col
        return None

    def place_next(self, name: str) -> tuple[int, int] | None:
        """把棋子放到第一个空位；棋盘满时返回 None（不放置）。"""
        cell = self.first_empty_cell()
        if cell is None:
            return None
        self.place_unit(cell[0], cell[1], name)
        return cell

    # ---------- 几何 ----------

    def hex_layout(self) -> HexLayout:
        if self._hex_layout is None:
            self._hex_layout = HexLayout.fit(max(self.width(), 1), max(self.height(), 1))
        return self._hex_layout

    def _cell_at(self, x: float, y: float) -> tuple[int, int] | None:
        return self.hex_layout().cell_at(x, y)

    def resizeEvent(self, event) -> None:
        self._hex_layout = HexLayout.fit(max(self.width(), 1), max(self.height(), 1))
        super().resizeEvent(event)

    # ---------- 绘制 ----------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), BOARD_BG)

        layout = self.hex_layout()
        painter.setFont(self._unit_font(layout.radius))
        for row in range(layout.rows):
            for col in range(layout.cols):
                self._draw_cell(painter, layout, row, col)
        painter.end()

    def _hex_path(self, layout: HexLayout, row: int, col: int, scale: float = 1.0) -> QPainterPath:
        points = layout.vertices(row, col, scale)
        path = QPainterPath()
        path.moveTo(QPointF(*points[0]))
        for pt in points[1:]:
            path.lineTo(QPointF(*pt))
        path.closeSubpath()
        return path

    def _draw_cell(self, painter: QPainter, layout: HexLayout, row: int, col: int) -> None:
        cell = (row, col)
        unit = self._placements.get(cell)

        # 格子底色
        cell_path = self._hex_path(layout, row, col)
        painter.setBrush(QBrush(EMPTY_FILL))
        if unit is None and self._hover_cell == cell:
            painter.setPen(QPen(HOVER_BORDER, 3))
        else:
            painter.setPen(QPen(EMPTY_BORDER, 1.5))
        painter.drawPath(cell_path)

        if unit is None:
            return

        # 棋子六边形（内缩一点，能看出格子边界）
        unit_path = self._hex_path(layout, row, col, UNIT_HEX_SCALE)
        painter.setBrush(QBrush(UNIT_FILL))
        painter.setPen(QPen(UNIT_BORDER, 2))
        painter.drawPath(unit_path)

        # 棋子名：写在六边形中部
        cx, cy = layout.center(row, col)
        text_rect = QRectF(
            cx - layout.hex_width / 2 + 4,
            cy - layout.radius / 2,
            layout.hex_width - 8,
            layout.radius,
        )
        painter.setPen(TEXT_COLOR)
        painter.drawText(text_rect, Qt.AlignCenter | Qt.TextWrapAnywhere, unit)

    @staticmethod
    def _unit_font(radius: float) -> QFont:
        font = QFont("Microsoft YaHei")
        font.setPixelSize(max(10, int(radius * 0.26)))
        font.setBold(True)
        return font

    # ---------- 鼠标交互：右键移除（左键点击格子不再放置/覆盖） ----------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.RightButton:
            pos = event.position()
            cell = self._cell_at(pos.x(), pos.y())
            if cell is not None:
                self.remove_unit(*cell)
        super().mousePressEvent(event)

    # ---------- 拖放交互 ----------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if not event.mimeData().hasText():
            event.ignore()
            return
        pos = event.position()
        cell = self._cell_at(pos.x(), pos.y())
        if cell is not None and cell in self._placements:
            cell = None  # 已有棋子的格子不接受拖放
        if cell != self._hover_cell:
            self._hover_cell = cell
            self.update()
        if cell is None:
            event.ignore()
        else:
            event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        if self._hover_cell is not None:
            self._hover_cell = None
            self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        pos = event.position()
        cell = self._cell_at(pos.x(), pos.y())
        name = event.mimeData().text().strip()
        self._hover_cell = None
        if cell is not None and name and cell not in self._placements:
            self.place_unit(cell[0], cell[1], name)
            event.acceptProposedAction()
        else:
            event.ignore()
        self.update()
