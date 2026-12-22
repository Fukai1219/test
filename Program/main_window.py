"""主窗口：左侧 S19 棋子列表（费用下拉 + 搜索筛选） + 右侧六边形棋盘。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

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

        # 搜索框：按棋子名筛选（与费用下拉叠加生效）
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("搜索棋子名…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._apply_filters)
        left_layout.addWidget(self.search_box)

        # 费用分类下拉条：全部 + 名单中出现的费用（1费、2费、3费、4费、5费、7费）
        self.cost_filter = QComboBox()
        self.cost_filter.addItem("全部", None)
        for cost in sorted({u.cost for u in self._units}):
            self.cost_filter.addItem(f"{cost}费", cost)
        self.cost_filter.currentIndexChanged.connect(self._apply_filters)
        left_layout.addWidget(self.cost_filter)

        left_layout.addWidget(self.unit_list, 1)

        # 棋盘棋子计数（上限 10）
        self.count_label = QLabel()
        left_layout.addWidget(self.count_label)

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

        self.board.placementsChanged.connect(self._update_board_count)
        self._apply_filters()
        self._update_board_count()

    def _apply_filters(self, *_args) -> None:
        cost = self.cost_filter.currentData()
        keyword = self.search_box.text().strip().lower()
        units = [
            u
            for u in self._units
            if (cost is None or u.cost == cost)
            and (not keyword or keyword in u.name.lower())
        ]
        self.unit_list.set_units(units)
        self.title_label.setText(f"S19 棋子（{len(units)} 个）")

    def _update_board_count(self) -> None:
        count = len(self.board.placements())
        limit = BoardWidget.MAX_UNITS
        if count >= limit:
            self.count_label.setText(f"棋盘棋子：{count} / {limit}（已满）")
            self.count_label.setStyleSheet("color: #c0392b; font-weight: 600;")
        else:
            self.count_label.setText(f"棋盘棋子：{count} / {limit}")
            self.count_label.setStyleSheet("color: #333;")

    def _on_unit_clicked(self, item) -> None:
        if self.unit_list.was_just_dragged():
            return  # 拖拽刚结束可能伴随一次 click 信号，忽略以免多放一个
        self.board.place_next(item.text())
