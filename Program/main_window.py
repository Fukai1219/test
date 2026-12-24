"""主窗口：左侧棋子选择面板 + 右侧三阶段棋盘页签（各自保留棋子）、右上角人口、下方羁绊条。"""
from __future__ import annotations

from collections import Counter

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from board_widget import BoardWidget
from data import KDA_TRAIT, load_units
from synergy_bar import SynergyBar
from unit_palette import UnitPaletteWidget

STAGE_NAMES = ("第一阶段", "第二阶段", "第三阶段")


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self._units = load_units()
        self._units_by_name = {u.name: u for u in self._units}
        traits_by_name = {u.name: u.traits for u in self._units}

        # ---- 左侧：棋子选择面板 ----
        self.unit_palette = UnitPaletteWidget()
        self.unit_palette.setFixedWidth(280)
        self.unit_palette.unitClicked.connect(self._on_unit_clicked)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 6, 10)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        left_layout.addWidget(self.title_label)

        # 搜索框：按棋子名筛选
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("搜索棋子名…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._apply_filters)
        left_layout.addWidget(self.search_box)

        left_layout.addWidget(self.unit_palette, 1)

        hint = QLabel("点击棋子自动放到第一个空位（重复点击升星），或拖拽到棋盘指定格子；棋盘上的棋子可拖动换位；右键棋子可移除。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        left_layout.addWidget(hint)

        # ---- 右侧：阶段页签 + 三块独立棋盘 + 下方羁绊条 ----
        self.stage_tabs = QTabBar()
        self.board_stack = QStackedWidget()
        self.boards: list[BoardWidget] = []
        for _ in STAGE_NAMES:
            board = BoardWidget()
            board.set_unit_traits(traits_by_name)
            board.placementsChanged.connect(self._on_board_changed)
            self.board_stack.addWidget(board)
            self.boards.append(board)

        self.synergy_bar = SynergyBar()

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(4, 8, 6, 8)
        right_layout.setSpacing(6)
        right_layout.addWidget(self.stage_tabs)
        right_layout.addWidget(self.board_stack, 1)
        right_layout.addWidget(self.synergy_bar)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_panel)
        root.addWidget(right_panel, 1)
        self.setCentralWidget(central)

        self.stage_tabs.currentChanged.connect(self._on_stage_changed)
        for name in STAGE_NAMES:
            self.stage_tabs.addTab(name)
        self._update_stage_tabs()
        self._refresh_synergy()
        self._apply_filters()

    @property
    def board(self) -> BoardWidget:
        """当前页签对应的棋盘。"""
        index = self.stage_tabs.currentIndex()
        if 0 <= index < len(self.boards):
            return self.boards[index]
        return self.boards[0]

    # ---------- 左侧筛选 ----------

    def _apply_filters(self, *_args) -> None:
        keyword = self.search_box.text().strip().lower()
        units = [u for u in self._units if not keyword or keyword in u.name.lower()]
        self.unit_palette.set_units(units)
        self.title_label.setText(f"S19 棋子（{len(units)} 个）")

    # ---------- 棋盘 / 页签 ----------

    def _on_unit_clicked(self, name: str) -> None:
        self.board.place_next(name)

    def _on_board_changed(self) -> None:
        self._update_stage_tabs()
        self._refresh_synergy()

    def _on_stage_changed(self, index: int) -> None:
        self.board_stack.setCurrentIndex(index)
        self._refresh_synergy()

    def _update_stage_tabs(self) -> None:
        for i, name in enumerate(STAGE_NAMES):
            if i < len(self.boards):
                self.stage_tabs.setTabText(i, f"{name}（{self.boards[i].player_unit_count()} 人）")

    # ---------- 羁绊统计（棋盘正下方横排） ----------

    def _refresh_synergy(self) -> None:
        counter: Counter[str] = Counter()
        for placed in self.board.placements().values():
            unit = self._units_by_name.get(placed.name)
            if unit is None:
                continue
            for trait in unit.traits:
                # K/DA 特殊化：按场上 K/DA 棋子的总星级计数（三个三星 = 9），其余羁绊按棋子个数
                counter[trait] += placed.stars if trait == KDA_TRAIT else 1
        ordered = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        self.synergy_bar.set_stats(ordered)
