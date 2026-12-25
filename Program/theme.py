"""主题配色：费用颜色（棋子六边形边框与填充同色，后续贴图用的占位色）与对比文字色。"""
from __future__ import annotations

from PySide6.QtGui import QColor

# 费用 → 六边形颜色（边框和填充用同一种颜色）
COST_COLORS: dict[int, str] = {
    1: "#ffffff",  # 1 费 白色
    2: "#2ea043",  # 2 费 绿色
    3: "#2f81f7",  # 3 费 蓝色
    4: "#8b5cf6",  # 4 费 紫色
    5: "#ffd700",  # 5 费 金黄色
    7: "#2f81f7",  # 7 费 蓝色
}
DEFAULT_COST_COLOR = "#3d6db5"

DARK_TEXT = QColor("#1c2128")
LIGHT_TEXT = QColor("#ffffff")


def cost_color(cost: int | None) -> QColor:
    """按费用返回棋子六边形颜色（未知费用用默认蓝）。"""
    return QColor(COST_COLORS.get(cost if cost is not None else -1, DEFAULT_COST_COLOR))


def text_color_on(background: QColor) -> QColor:
    """给背景色挑对比文字色：亮底（白/金）用深色字，暗底用白字。"""
    brightness = (
        background.red() * 299 + background.green() * 587 + background.blue() * 114
    ) / 1000
    return DARK_TEXT if brightness > 150 else LIGHT_TEXT
