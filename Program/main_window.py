"""主窗口：左侧 S19 棋子列表（按费用下拉筛选） + 右侧六边形棋盘。"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

from board_widget import BoardWidget
from data import load_units
from unit_list_widget import UnitListWidget


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self._units = load_units()

        self.board = BoardWidget()
        self.unit_list = UnitListWidget()
        self.unit_list.setFixedWidth(230)
        self.unit_list.itemClicked.connect(self._on_unit_clicked)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 6, 10)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        left_layout.addWidget(self.title_label)

        # 费用分类下拉条：全部 + 名单中出现的费用（1费、2费、3费、4费、5费、7费）
        self.cost_filter = QComboBox()
        self.cost_filter.addItem("全部", None)
        for cost in sorted({u.cost for u in self._units}):
            self.cost_filter.addItem(f"{cost}费", cost)
        self.cost_filter.currentIndexChanged.connect(self._apply_cost_filter)
        left_layout.addWidget(self.cost_filter)

        left_layout.addWidget(self.unit_list, 1)

        hint = QLabel("点击棋子自动放到第一个空位，或拖拽到棋盘指定格子；右键点击棋盘上的棋子可移除。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        left_layout.addWidget(hint)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_panel)
        root.addWidget(self.board, 1)
        self.setCentralWidget(central)

        self._apply_cost_filter()

    def _apply_cost_filter(self, _index: int = 0) -> None:
        cost = self.cost_filter.currentData()
        units = self._units if cost is None else [u for u in self._units if u.cost == cost]
        self.unit_list.set_units(units)
        self.title_label.setText(f"S19 棋子（{len(units)} 个）")

    def _on_unit_clicked(self, item) -> None:
        if self.unit_list.was_just_dragged():
            return  # 拖拽刚结束可能伴随一次 click 信号，忽略以免多放一个
        self.board.place_next(item.text())
