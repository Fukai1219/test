"""棋盘正下方的当前羁绊条：每个羁绊一个标签块，按数量从多到少横向排列（放不下自动换行）。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLabel, QLayout, QSizePolicy, QWidget

CHIP_STYLE = (
    "background: #2e3642; color: #e6edf3; border: 1px solid #4a5568;"
    " border-radius: 10px; padding: 3px 10px; font-size: 13px;"
)
EMPTY_STYLE = "color: #8b949e; font-size: 13px; padding: 3px 2px;"


class FlowLayout(QLayout):
    """横向流式布局：从左到右排，放不下就换行。"""

    def __init__(self, parent=None, h_spacing: int = 8, v_spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list = []
        self._h_spacing = h_spacing
        self._v_spacing = v_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x = area.x()
        y = area.y()
        line_height = 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > area.right() + 1 and line_height > 0:
                x = area.x()
                y += line_height + self._v_spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._h_spacing
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + margins.bottom()


class SynergyBar(QWidget):
    """当前羁绊横排显示条（棋盘正下方）；数量多的羁绊排在前面。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = FlowLayout(self)
        self._stats: list[tuple[str, int]] = []
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.set_stats([])

    def stats(self) -> list[tuple[str, int]]:
        """当前显示的 [(羁绊名, 数量), ...]（已按数量降序）。"""
        return list(self._stats)

    def chip_texts(self) -> list[str]:
        """当前各标签块的文字（按添加顺序）。"""
        out: list[str] = []
        for i in range(self._layout.count()):
            item = self._layout.itemAt(i)
            widget = item.widget() if item is not None else None
            if widget is not None:
                out.append(widget.text())
        return out

    def set_stats(self, stats: list[tuple[str, int]]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._stats = sorted(stats, key=lambda kv: (-kv[1], kv[0]))
        if not self._stats:
            empty = QLabel("当前羁绊：—")
            empty.setStyleSheet(EMPTY_STYLE)
            self._layout.addWidget(empty)
        else:
            for trait, count in self._stats:
                chip = QLabel(f"{trait} {count}")
                chip.setStyleSheet(CHIP_STYLE)
                self._layout.addWidget(chip)
        self.updateGeometry()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._layout.heightForWidth(width)

    def sizeHint(self) -> QSize:
        width = max(self.width(), 400)
        return QSize(width, self._layout.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:
        return QSize(0, 28)
