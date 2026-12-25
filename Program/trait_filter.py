"""搜索框右侧的羁绊筛选下拉：点开后在浮层里横铺全部羁绊 chips（无需滚动）。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QWidget

from synergy_bar import FlowLayout

POPUP_WIDTH = 520  # 浮层宽度：羁绊 chips 横铺换行，不设滚动条

CHIP_STYLE = (
    "QPushButton { background: #2e3642; color: #e6edf3; border: 1px solid #4a5568;"
    " border-radius: 10px; padding: 4px 10px; font-size: 13px; }"
    "QPushButton:hover { border-color: #ffd166; }"
)
CHIP_SELECTED_STYLE = (
    "QPushButton { background: #3d6db5; color: #ffffff; border: 1px solid #a9cbff;"
    " border-radius: 10px; padding: 4px 10px; font-size: 13px; }"
)


class TraitFilterPopup(QFrame):
    """羁绊筛选浮层：横铺 chips；点某个羁绊发出 traitChosen(羁绊名)，点「全部」发出 None。"""

    traitChosen = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setFrameShape(QFrame.StyledPanel)
        self._flow = FlowLayout(self, h_spacing=6, v_spacing=6)
        self._flow.setContentsMargins(8, 8, 8, 8)
        self._traits: list[str] = []
        self._current: str | None = None

    def traits(self) -> list[str]:
        """浮层当前列出的羁绊（不含「全部」）。"""
        return list(self._traits)

    def chip_texts(self) -> list[str]:
        texts: list[str] = []
        for i in range(self._flow.count()):
            item = self._flow.itemAt(i)
            w = item.widget() if item is not None else None
            if w is not None:
                texts.append(w.text())
        return texts

    def rebuild(self, traits: list[str], current: str | None) -> None:
        """重建 chips：首个是「全部」（清空筛选），其后为全部可选羁绊。"""
        self._traits = list(traits)
        self._current = current
        while self._flow.count():
            item = self._flow.takeAt(0)
            w = item.widget() if item is not None else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._add_chip("全部", None)
        for trait in self._traits:
            self._add_chip(trait, trait)
        height = self._flow.heightForWidth(POPUP_WIDTH)
        self.setFixedWidth(POPUP_WIDTH)
        self.setFixedHeight(max(height + 4, 40))

    def _add_chip(self, text: str, trait: str | None) -> None:
        btn = QPushButton(text)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(CHIP_SELECTED_STYLE if trait == self._current else CHIP_STYLE)
        btn.clicked.connect(lambda _checked=False, value=trait: self._choose(value))
        self._flow.addWidget(btn)

    def _choose(self, trait: str | None) -> None:
        self.traitChosen.emit(trait)
        self.close()
