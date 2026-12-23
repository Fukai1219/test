"""主窗口：左侧棋子选择面板（六边形网格 + 搜索 + 当前羁绊） + 右侧六边形棋盘。"""
from __future__ import annotations

from collections import Counter

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QMainWindow, QVBoxLayout, QWidget

from board_widget import BoardWidget
from data import KDA_TRAIT, load_units
from unit_palette import UnitPaletteWidget


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self._units = load_units()
        self._units_by_name = {u.name: u for u in self._units}

        self.board = BoardWidget()
        self.board.set_unit_traits({u.name: u.traits for u in self._units})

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

        # 棋盘棋子计数（上限 10）
        self.count_label = QLabel()
        left_layout.addWidget(self.count_label)

        # 当前羁绊统计（随棋盘棋子实时刷新）
        self.synergy_label = QLabel()
        self.synergy_label.setWordWrap(True)
        left_layout.addWidget(self.synergy_label)

        hint = QLabel("点击棋子自动放到第一个空位，或拖拽到棋盘指定格子；棋盘上的棋子可拖动换位；右键棋子可移除。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        left_layout.addWidget(hint)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_panel)
        root.addWidget(self.board, 1)
        self.setCentralWidget(central)

        self.board.placementsChanged.connect(self._on_board_changed)
        self._apply_filters()
        self._on_board_changed()

    def _apply_filters(self, *_args) -> None:
        keyword = self.search_box.text().strip().lower()
        units = [u for u in self._units if not keyword or keyword in u.name.lower()]
        self.unit_palette.set_units(units)
        self.title_label.setText(f"S19 棋子（{len(units)} 个）")

    def _on_board_changed(self) -> None:
        self._update_board_count()
        self._update_synergy_stats()

    def _update_board_count(self) -> None:
        count = self.board.player_unit_count()
        limit = BoardWidget.MAX_UNITS
        if count >= limit:
            self.count_label.setText(f"棋盘棋子：{count} / {limit}（已满）")
            self.count_label.setStyleSheet("color: #c0392b; font-weight: 600;")
        else:
            self.count_label.setText(f"棋盘棋子：{count} / {limit}")
            self.count_label.setStyleSheet("color: #333;")

    def _update_synergy_stats(self) -> None:
        counter: Counter[str] = Counter()
        for placed in self.board.placements().values():
            unit = self._units_by_name.get(placed.name)
            if unit is None:
                continue
            for trait in unit.traits:
                # K/DA 特殊化：按场上 K/DA 棋子的总星级计数（三个三星 = 9），其余羁绊按棋子个数
                counter[trait] += placed.stars if trait == KDA_TRAIT else 1
        if not counter:
            self.synergy_label.setText("当前羁绊：—")
            return
        ordered = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        text = "、".join(f"{trait} {count}" for trait, count in ordered)
        self.synergy_label.setText(f"当前羁绊：{text}")

    def _on_unit_clicked(self, name: str) -> None:
        self.board.place_next(name)
