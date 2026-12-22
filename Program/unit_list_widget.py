"""左侧棋子列表：可滚动，显示棋子名，支持把棋子拖拽到棋盘。"""
from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem

from data import Unit


class UnitListWidget(QListWidget):
    """棋子列表。拖拽时用纯文本 MIME 传递棋子名，棋盘按文本接收。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setDefaultDropAction(Qt.CopyAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setSpacing(2)

    def set_units(self, units: list[Unit]) -> None:
        self.clear()
        for unit in units:
            item = QListWidgetItem(unit.name)
            item.setData(Qt.UserRole, unit.id)
            item.setToolTip(f"{unit.name}（{unit.cost} 费）")
            self.addItem(item)

    def startDrag(self, supported_actions) -> None:
        item = self.currentItem()
        if item is None:
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(item.text())
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)
