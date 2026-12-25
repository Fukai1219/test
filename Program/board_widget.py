"""棋盘组件：4×7 交错六边形棋盘，支持点击自动补位 / 升星（最高 4 星）、拖拽放置、
棋盘内拖动换位、右键移除、摇滚恶魔羁绊触发特殊棋子「地狱偶像」。
"""
from __future__ import annotations

from dataclasses import dataclass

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
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from board_geometry import HexLayout
from theme import cost_color, text_color_on

BOARD_BG = QColor("#1c2128")
EMPTY_FILL = QColor("#2e3642")
EMPTY_BORDER = QColor("#566175")
UNIT_FILL = QColor("#3d6db5")
UNIT_BORDER = QColor("#a9cbff")
SPECIAL_FILL = QColor("#7a4bb8")  # 特殊棋子（地狱偶像）底色
SPECIAL_BORDER = QColor("#d3b0ff")
HOVER_BORDER = QColor("#ffd166")
TEXT_COLOR = QColor("#ffffff")
POPULATION_STYLE = "color: #e6edf3; font-size: 17px; font-weight: 700;"
POPULATION_FULL_STYLE = "color: #e74c3c; font-size: 17px; font-weight: 700;"

UNIT_HEX_SCALE = 0.86  # 棋子六边形相对格子六边形的内缩比例

MOVE_MIME = "application/x-tft-board-move"  # 棋盘内拖动换位：数据为 "row,col"

MAX_STAR = 4  # 棋子上限 4 星（点 4 次后不再升星）
# 星级 → 五角星颜色：1 铜黄色 / 2 银色 / 3 金黄色 / 4 青绿色
STAR_COLORS = {
    1: QColor("#d08a4a"),
    2: QColor("#c9d1d9"),
    3: QColor("#ffd700"),
    4: QColor("#2dd4bf"),
}

SPECIAL_UNIT_NAME = "地狱偶像"  # 摇滚恶魔羁绊触发的特殊棋子（不在棋子池里）
SPECIAL_TRIGGER_TRAIT = "摇滚恶魔"
# 摇滚恶魔羁绊数量下限 → 地狱偶像星级：3→1 星、4→2 星、5→3 星、7→4 星
SPECIAL_STAR_LEVELS = ((7, 4), (5, 3), (4, 2), (3, 1))


@dataclass(frozen=True)
class BoardUnit:
    """棋盘上的一个棋子：名称 + 星级（1-4）。"""

    name: str
    stars: int = 1


class BoardWidget(QWidget):
    """模拟金铲铲棋盘。

    交互：
    - 左侧点击棋子 → 该棋子已在棋盘上则升 1 星（1→2→3→4，4 星封顶）；
      否则由 place_next() 放到棋盘第一个空位（1 星）；
    - 同一棋子棋盘上不能重复（把同名棋子拖进棋盘会被拒绝）；
    - 把左侧列表里的棋子拖到指定空格放下（纯文本 MIME 传棋子名，1 星）；
    - 按住棋盘上的棋子拖到另一个空格换位，拖到另一个棋子上则两棋子交换位置（星级跟着棋子走）；
    - 已有棋子的格子不接受放置/移动落点，不会覆盖原棋子；
    - 右键点击棋盘上的棋子移除（地狱偶像不能删除）；
    - 玩家棋子最多 MAX_UNITS（10）个，地狱偶像不计入；
    - 摇滚恶魔羁绊数量到 3 时，一个空位出现特殊棋子「地狱偶像」（1 星），
      数量 4/5/7 时依次升为 2/3/4 星；跌破 3 时消失。
    """

    placementsChanged = Signal()
    MAX_UNITS = 10
    MAX_STARS = MAX_STAR

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setMinimumSize(560, 360)

        self._hex_layout: HexLayout | None = None
        self._placements: dict[tuple[int, int], BoardUnit] = {}
        self._hover_cell: tuple[int, int] | None = None
        # 棋盘内拖动换位的按下状态
        self._press_cell: tuple[int, int] | None = None
        self._press_pos: QPointF | None = None
        # 悬停 tooltip（棋子名 → 羁绊列表）与费用查表（棋子六边形按费用取色）
        self._unit_traits: dict[str, tuple[str, ...]] = {}
        self._unit_costs: dict[str, int] = {}
        self._tooltip_key: tuple[str, int] | None = None
        # 右上角人口显示（EG：4人）
        self.population_label = QLabel(self)
        self.population_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._update_population_label()

    # ---------- 公开接口（主窗口 / 后续模块使用） ----------

    def place_unit(self, row: int, col: int, name: str, stars: int = 1) -> None:
        self._placements[(row, col)] = BoardUnit(name, max(1, min(MAX_STAR, stars)))
        self._notify_changed()

    def remove_unit(self, row: int, col: int) -> None:
        unit = self._placements.get((row, col))
        if unit is None or unit.name == SPECIAL_UNIT_NAME:
            return  # 空位 / 地狱偶像（不能删除）
        del self._placements[(row, col)]
        self._notify_changed()

    def unit_at(self, row: int, col: int) -> BoardUnit | None:
        return self._placements.get((row, col))

    def placements(self) -> dict[tuple[int, int], BoardUnit]:
        """当前棋盘快照：{(row, col): BoardUnit}（副本）。"""
        return dict(self._placements)

    def clear_units(self) -> None:
        if self._placements:
            self._placements.clear()
            self._notify_changed()

    def set_unit_traits(self, traits_by_name: dict[str, tuple[str, ...]]) -> None:
        """设置 棋子名 → 羁绊列表 的查表（tooltip 与特殊棋子联动用）。"""
        self._unit_traits = dict(traits_by_name)

    def set_unit_costs(self, costs_by_name: dict[str, int]) -> None:
        """设置 棋子名 → 费用 的查表（棋子六边形边框+填充按费用取色）。"""
        self._unit_costs = dict(costs_by_name)

    def player_unit_count(self) -> int:
        """玩家放置的棋子数（不含特殊棋子地狱偶像）。"""
        return sum(1 for u in self._placements.values() if u.name != SPECIAL_UNIT_NAME)

    def is_full(self) -> bool:
        """玩家棋子数量是否已达上限（10 个，地狱偶像不计入）。"""
        return self.player_unit_count() >= self.MAX_UNITS

    def find_unit_cell(self, name: str) -> tuple[int, int] | None:
        """返回名为 name 的棋子所在格；不在棋盘上返回 None。"""
        for cell, unit in self._placements.items():
            if unit.name == name:
                return cell
        return None

    def upgrade_star(self, cell: tuple[int, int]) -> bool:
        """给格子里的棋子升 1 星（上限 4 星）；空位 / 特殊棋子 / 已满星返回 False。"""
        unit = self._placements.get(cell)
        if unit is None or unit.name == SPECIAL_UNIT_NAME or unit.stars >= MAX_STAR:
            return False
        self._placements[cell] = BoardUnit(unit.name, unit.stars + 1)
        self._notify_changed()
        return True

    def first_empty_cell(self) -> tuple[int, int] | None:
        """按行优先（第 0 行左→右，然后下一行……）返回第一个空位；棋盘无空位返回 None。"""
        layout = self.hex_layout()
        for row in range(layout.rows):
            for col in range(layout.cols):
                if (row, col) not in self._placements:
                    return row, col
        return None

    def place_next(self, name: str) -> tuple[int, int] | None:
        """点击左侧棋子：棋盘上已有同名棋子 → 升 1 星（4 星封顶）并返回其位置；
        否则放到第一个空位（1 星）；玩家棋子已满 10 个或棋盘无空位时返回 None。
        """
        cell = self.find_unit_cell(name)
        if cell is not None:
            self.upgrade_star(cell)
            return cell
        if self.is_full():
            return None
        cell = self.first_empty_cell()
        if cell is None:
            return None
        self.place_unit(cell[0], cell[1], name)
        return cell

    # ---------- 摇滚恶魔 → 地狱偶像 ----------

    def _trigger_trait_count(self) -> int:
        """场上属于「摇滚恶魔」羁绊的玩家棋子个数（不含地狱偶像）。"""
        return sum(
            1
            for unit in self._placements.values()
            if unit.name != SPECIAL_UNIT_NAME
            and SPECIAL_TRIGGER_TRAIT in self._unit_traits.get(unit.name, ())
        )

    @staticmethod
    def special_stars_for(trait_count: int) -> int:
        """摇滚恶魔羁绊数量对应的地狱偶像星级：3→1、4→2、5→3、≥7→4；不足 3 返回 0（不出现）。"""
        for threshold, stars in SPECIAL_STAR_LEVELS:
            if trait_count >= threshold:
                return stars
        return 0

    def _sync_special_unit(self) -> None:
        """按摇滚恶魔羁绊数量同步地狱偶像：出现 / 升星 / 降星 / 消失（已有位置不动）。"""
        target = self.special_stars_for(self._trigger_trait_count())
        cell = self.find_unit_cell(SPECIAL_UNIT_NAME)
        if target <= 0:
            if cell is not None:
                del self._placements[cell]
            return
        if cell is None:
            empty = self.first_empty_cell()
            if empty is not None:
                self._placements[empty] = BoardUnit(SPECIAL_UNIT_NAME, target)
        elif self._placements[cell].stars != target:
            self._placements[cell] = BoardUnit(SPECIAL_UNIT_NAME, target)

    def _notify_changed(self) -> None:
        """棋盘状态变化的统一出口：同步特殊棋子后刷新并广播。"""
        self._sync_special_unit()
        self._reset_tooltip()
        self._update_population_label()
        self.update()
        self.placementsChanged.emit()

    # ---------- 右上角人口显示 ----------

    def _update_population_label(self) -> None:
        count = self.player_unit_count()
        if count >= self.MAX_UNITS:
            self.population_label.setText(f"{count}人（已满）")
            self.population_label.setStyleSheet(POPULATION_FULL_STYLE)
        else:
            self.population_label.setText(f"{count}人")
            self.population_label.setStyleSheet(POPULATION_STYLE)
        self._place_population_label()

    def _place_population_label(self) -> None:
        self.population_label.adjustSize()
        x = max(0, self.width() - self.population_label.width() - 14)
        self.population_label.move(x, 10)

    # ---------- 几何 ----------

    def hex_layout(self) -> HexLayout:
        if self._hex_layout is None:
            self._hex_layout = HexLayout.fit(max(self.width(), 1), max(self.height(), 1))
        return self._hex_layout

    def _cell_at(self, x: float, y: float) -> tuple[int, int] | None:
        return self.hex_layout().cell_at(x, y)

    def resizeEvent(self, event) -> None:
        self._hex_layout = HexLayout.fit(max(self.width(), 1), max(self.height(), 1))
        self._place_population_label()
        super().resizeEvent(event)

    # ---------- 绘制 ----------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), BOARD_BG)

        layout = self.hex_layout()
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
        if self._hover_cell == cell:
            painter.setPen(QPen(HOVER_BORDER, 3))  # 拖放落点高亮（空格或交换目标）
        else:
            painter.setPen(QPen(EMPTY_BORDER, 1.5))
        painter.drawPath(cell_path)

        if unit is None:
            return

        # 棋子六边形（内缩一点，能看出格子边界）
        # 普通棋子：边框+填充同一费用色（后续贴图）；特殊棋子（地狱偶像）用紫色区分
        is_special = unit.name == SPECIAL_UNIT_NAME
        if is_special:
            fill_color, border_color = SPECIAL_FILL, SPECIAL_BORDER
        else:
            fill_color = cost_color(self._unit_costs.get(unit.name))
            border_color = fill_color
        unit_path = self._hex_path(layout, row, col, UNIT_HEX_SCALE)
        painter.setBrush(QBrush(fill_color))
        painter.setPen(QPen(border_color, 2))
        painter.drawPath(unit_path)

        # 棋子名：写在六边形中部偏上
        cx, cy = layout.center(row, col)
        painter.setFont(self._unit_font(layout.radius))
        painter.setPen(TEXT_COLOR if is_special else text_color_on(fill_color))
        name_rect = QRectF(
            cx - layout.hex_width / 2 + 6,
            cy - layout.radius * 0.70,
            layout.hex_width - 12,
            layout.radius * 0.86,
        )
        painter.drawText(name_rect, Qt.AlignCenter | Qt.TextWrapAnywhere, unit.name)

        # 星级：名称下方一排五角星（颜色：1 铜黄 / 2 银 / 3 金 / 4 青绿）
        star_font = QFont("Microsoft YaHei")
        star_font.setPixelSize(max(9, int(layout.radius * 0.30)))
        star_font.setBold(True)
        painter.setFont(star_font)
        star_rect = QRectF(
            cx - layout.hex_width / 2,
            cy + layout.radius * 0.18,
            layout.hex_width,
            layout.radius * 0.52,
        )
        star_text = "★" * unit.stars
        # 深色描边垫底，保证任何费用底色上星星都清晰
        painter.setPen(QColor("#0d1117"))
        painter.drawText(star_rect.translated(1.0, 1.0), Qt.AlignHCenter | Qt.AlignVCenter, star_text)
        painter.setPen(STAR_COLORS.get(unit.stars, STAR_COLORS[1]))
        painter.drawText(star_rect, Qt.AlignHCenter | Qt.AlignVCenter, star_text)

    @staticmethod
    def _unit_font(radius: float) -> QFont:
        font = QFont("Microsoft YaHei")
        font.setPixelSize(max(10, int(radius * 0.26)))
        font.setBold(True)
        return font

    # ---------- 鼠标交互：右键移除 / 左键拖动换位 / 悬停 tooltip ----------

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
            # 悬停棋盘上的棋子 → tooltip 显示名称、星级与羁绊
            pos = event.position()
            cell = self._cell_at(pos.x(), pos.y())
            unit = self._placements.get(cell) if cell is not None else None
            key = (unit.name, unit.stars) if unit is not None else None
            if key != self._tooltip_key:
                self._tooltip_key = key
                self.setToolTip(self._tooltip_for(unit) if unit else "")
        super().mouseMoveEvent(event)

    def _reset_tooltip(self) -> None:
        self._tooltip_key = None
        self.setToolTip("")

    def _tooltip_for(self, unit: BoardUnit) -> str:
        title = f"{unit.name}（{unit.stars} 星）"
        traits = self._unit_traits.get(unit.name)
        if traits:
            return f"{title}\n羁绊：{'、'.join(traits)}"
        return title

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
            if src is None or src == cell or src not in self._placements:
                return None  # 无效源 / 拖回原格 / 源格已空
            return cell  # 空格 → 移动；已占格 → 两棋子交换位置
        if mime.hasText():
            name = mime.text().strip()
            if (
                not name
                or cell in self._placements
                or self.is_full()
                or self.find_unit_cell(name) is not None
            ):
                return None  # 空文本 / 已占格 / 已达 10 个上限 / 棋盘上已有同名棋子（不能重复）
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
            unit = self._placements.pop(src, None) if src is not None else None
            if unit is not None:
                target = self._placements.get(cell)
                if target is not None:
                    self._placements[src] = target  # 目标已占 → 两棋子互换位置（星级跟着棋子走）
                self._placements[cell] = unit
                self._notify_changed()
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
