"""主窗口：左侧棋子选择面板（六边形网格 + 搜索） + 右侧六边形棋盘。"""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QMainWindow, QVBoxLayout, QWidget

from board_widget import BoardWidget
from data import load_units
from unit_palette import UnitPaletteWidget


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self._units = load_units()

        self.board = BoardWidget()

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
        keyword = self.search_box.text().strip().lower()
        units = [u for u in self._units if not keyword or keyword in u.name.lower()]
        self.unit_palette.set_units(units)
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

    def _on_unit_clicked(self, name: str) -> None:
        self.board.place_next(name)
