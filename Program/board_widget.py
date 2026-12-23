"""棋盘组件：4×7 交错六边形棋盘，支持点击自动补位、拖拽放置、棋盘内拖动换位、右键移除。"""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDrag,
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
from PySide6.QtWidgets import QApplication, QWidget

from board_geometry import HexLayout

BOARD_BG = QColor("#1c2128")
EMPTY_FILL = QColor("#2e3642")
EMPTY_BORDER = QColor("#566175")
UNIT_FILL = QColor("#3d6db5")
UNIT_BORDER = QColor("#a9cbff")
HOVER_BORDER = QColor("#ffd166")
TEXT_COLOR = QColor("#ffffff")

UNIT_HEX_SCALE = 0.86  # 棋子六边形相对格子六边形的内缩比例

MOVE_MIME = "application/x-tft-board-move"  # 棋盘内拖动换位：数据为 "row,col"


class BoardWidget(QWidget):
    """模拟金铲铲棋盘。

    交互：
    - 左侧点击棋子 → 由 place_next() 自动放到棋盘第一个空位
      （第 0 行从左到右，满了换下一行，直到最后一行）；
    - 把左侧列表里的棋子拖到指定空格放下（纯文本 MIME 传棋子名）；
    - 按住棋盘上的棋子拖到另一个空格换位（MOVE_MIME 传源格坐标）；
    - 已有棋子的格子不接受放置/移动落点，不会覆盖原棋子；
    - 右键点击棋盘上的棋子移除；
    - 棋盘最多 MAX_UNITS（10）个棋子，满后不再接受新棋子（棋盘内移动不受限）。
    """

    placementsChanged = Signal()
    MAX_UNITS = 10

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setMinimumSize(560, 360)

        self._hex_layout: HexLayout | None = None
        self._placements: dict[tuple[int, int], str] = {}
        self._hover_cell: tuple[int, int] | None = None
        # 棋盘内拖动换位的按下状态
        self._press_cell: tuple[int, int] | None = None
        self._press_pos: QPointF | None = None
        # 悬停 tooltip（棋子名 → 羁绊列表）
        self._unit_traits: dict[str, tuple[str, ...]] = {}
        self._tooltip_name: str | None = None

    # ---------- 公开接口（主窗口 / 后续模块使用） ----------

    def place_unit(self, row: int, col: int, name: str) -> None:
        self._placements[(row, col)] = name
        self._reset_tooltip()
        self.update()
        self.placementsChanged.emit()

    def remove_unit(self, row: int, col: int) -> None:
        if self._placements.pop((row, col), None) is not None:
            self._reset_tooltip()
            self.update()
            self.placementsChanged.emit()

    def unit_at(self, row: int, col: int) -> str | None:
        return self._placements.get((row, col))

    def placements(self) -> dict[tuple[int, int], str]:
        """当前棋盘快照：{(row, col): 棋子名}（副本）。"""
        return dict(self._placements)

    def clear_units(self) -> None:
        if self._placements:
            self._placements.clear()
            self._reset_tooltip()
            self.update()
            self.placementsChanged.emit()

    def set_unit_traits(self, traits_by_name: dict[str, tuple[str, ...]]) -> None:
        """设置 棋子名 → 羁绊列表 的查表，供悬停 tooltip 显示。"""
        self._unit_traits = dict(traits_by_name)

    def is_full(self) -> bool:
        """棋子数量是否已达上限（10 个）。"""
        return len(self._placements) >= self.MAX_UNITS

    def first_empty_cell(self) -> tuple[int, int] | None:
        """按行优先（第 0 行左→右，然后下一行……）返回第一个空位；棋盘无空位返回 None。"""
        layout = self.hex_layout()
        for row in range(layout.rows):
            for col in range(layout.cols):
                if (row, col) not in self._placements:
                    return row, col
        return None

    def place_next(self, name: str) -> tuple[int, int] | None:
        """把棋子放到第一个空位；棋子数已达上限（10）或棋盘无空位时返回 None（不放置）。"""
        if self.is_full():
            return None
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

    # ---------- 鼠标交互：右键移除 / 左键拖动换位 ----------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        cell = self._cell_at(pos.x(), pos.y())
        if cell is not None:
            if event.button() == Qt.RightButton:
                self.remove_unit(*cell)
            elif event.button() == Qt.LeftButton and cell in self._placements:
                # 记下按下位置，移动超过系统拖拽阈值后发起棋盘内拖动
                self._press_cell = cell
                self._press_pos = pos
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._press_cell is not None
            and self._press_pos is not None
            and event.buttons() & Qt.LeftButton
        ):
            pos = event.position()
            moved = abs(pos.x() - self._press_pos.x()) + abs(pos.y() - self._press_pos.y())
            if moved >= QApplication.startDragDistance():
                src = self._press_cell
                self._press_cell = None
                self._press_pos = None
                self._start_move_drag(src)
                return
        if not event.buttons():
            # 悬停棋盘上的棋子 → tooltip 显示名称与羁绊
            pos = event.position()
            cell = self._cell_at(pos.x(), pos.y())
            name = self._placements.get(cell) if cell is not None else None
            if name != self._tooltip_name:
                self._tooltip_name = name
                self.setToolTip(self._tooltip_for(name) if name else "")
        super().mouseMoveEvent(event)

    def _reset_tooltip(self) -> None:
        self._tooltip_name = None
        self.setToolTip("")

    def _tooltip_for(self, name: str) -> str:
        traits = self._unit_traits.get(name)
        if traits:
            return f"{name}\n羁绊：{'、'.join(traits)}"
        return name

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._press_cell = None
        self._press_pos = None
        super().mouseReleaseEvent(event)

    def _start_move_drag(self, src_cell: tuple[int, int]) -> None:
        if self._placements.get(src_cell) is None:
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MOVE_MIME, f"{src_cell[0]},{src_cell[1]}".encode("ascii"))
        drag.setMimeData(mime)
        drag.exec(Qt.MoveAction)

    # ---------- 拖放交互（列表拖入 / 棋盘内移动共用落点判定） ----------

    @staticmethod
    def _move_source(mime: QMimeData) -> tuple[int, int] | None:
        if not mime.hasFormat(MOVE_MIME):
            return None
        try:
            text = bytes(mime.data(MOVE_MIME)).decode("ascii")
            row, col = text.split(",")
            return int(row), int(col)
        except (UnicodeDecodeError, ValueError):
            return None

    def _drop_target(self, mime: QMimeData, cell: tuple[int, int] | None) -> tuple[int, int] | None:
        """判断拖拽内容能否落在 cell，返回可落点；不可放返回 None。"""
        if cell is None:
            return None
        if mime.hasFormat(MOVE_MIME):
            src = self._move_source(mime)
            if src is None or src == cell or cell in self._placements:
                return None  # 无效源 / 拖回原格 / 目标已占
            return cell
        if mime.hasText():
            if cell in self._placements or self.is_full():
                return None  # 已占格或已达 10 个上限
            return cell
        return None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        mime = event.mimeData()
        if mime.hasFormat(MOVE_MIME) or mime.hasText():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        pos = event.position()
        cell = self._drop_target(event.mimeData(), self._cell_at(pos.x(), pos.y()))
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
        mime = event.mimeData()
        pos = event.position()
        cell = self._drop_target(mime, self._cell_at(pos.x(), pos.y()))
        self._hover_cell = None
        if cell is None:
            event.ignore()
            self.update()
            return

        if mime.hasFormat(MOVE_MIME):
            src = self._move_source(mime)
            name = self._placements.pop(src, None) if src is not None else None
            if name is not None:
                self.place_unit(cell[0], cell[1], name)
                event.acceptProposedAction()
            else:
                event.ignore()
        else:
            name = mime.text().strip()
            if name:
                self.place_unit(cell[0], cell[1], name)
                event.acceptProposedAction()
            else:
                event.ignore()
        self.update()
