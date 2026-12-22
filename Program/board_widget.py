"""棋盘组件：绘制 4×7 交错六边形棋盘，支持拖拽放置、点选放置、右键移除。"""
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
    - 把左侧列表里的棋子拖到格子上放下（拖放经纯文本 MIME 传递棋子名）；
    - 先点选左侧棋子，再左键点击空格子放下（可连续放多个相同棋子）；
    - 右键点击棋盘上的棋子移除。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(560, 360)

        self._hex_layout: HexLayout | None = None
        self._placements: dict[tuple[int, int], str] = {}
        self._pending_unit: str | None = None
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

    def set_pending_unit(self, name: str | None) -> None:
        """设置“点选待放置”的棋子；传 None 表示取消。"""
        self._pending_unit = name
        self.setCursor(Qt.PointingHandCursor if name else Qt.ArrowCursor)

    def pending_unit(self) -> str | None:
        return self._pending_unit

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

    # ---------- 鼠标交互：点选放置 / 右键移除 ----------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        cell = self._cell_at(pos.x(), pos.y())
        if cell is not None:
            if event.button() == Qt.RightButton:
                self.remove_unit(*cell)
            elif event.button() == Qt.LeftButton and self._pending_unit:
                self.place_unit(cell[0], cell[1], self._pending_unit)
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
        if cell is not None and name:
            self.place_unit(cell[0], cell[1], name)
            event.acceptProposedAction()
        else:
            event.ignore()
        self.update()
