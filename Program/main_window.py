"""主窗口：左侧 S19 棋子列表 + 右侧六边形棋盘。"""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

from board_widget import BoardWidget
from data import load_units
from unit_list_widget import UnitListWidget


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self.board = BoardWidget()
        self.unit_list = UnitListWidget()
        self.unit_list.setFixedWidth(230)
        self.unit_list.set_units(load_units())
        self.unit_list.itemClicked.connect(self._on_unit_clicked)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 6, 10)

        title = QLabel(f"S19 棋子（{self.unit_list.count()} 个）")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        left_layout.addWidget(title)
        left_layout.addWidget(self.unit_list, 1)

        hint = QLabel("拖拽棋子到棋盘，或点选棋子后点击棋盘格放置；右键点击棋盘上的棋子可移除。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        left_layout.addWidget(hint)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_panel)
        root.addWidget(self.board, 1)
        self.setCentralWidget(central)

    def _on_unit_clicked(self, item) -> None:
        self.board.set_pending_unit(item.text())
