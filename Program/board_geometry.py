"""棋盘六边形几何（纯 Python，不依赖 Qt，便于测试与复用）。

棋盘为 4 行 × 7 列的尖顶朝上（pointy-top）六边形：
- 同一行相邻格子中心水平间距 = 六边形宽度；
- 相邻两行垂直间距 = 1.5 * 半径，奇数行整体向右错开半格（交错排列）。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

ROWS = 4
COLS = 7

SQRT3 = math.sqrt(3)


@dataclass(frozen=True)
class HexLayout:
    """一次布局的结果：半径 + 原点，所有格子位置由此推导。"""

    radius: float
    origin_x: float  # 第 0 行（偶数行）第 0 列六边形中心的 x
    origin_y: float  # 第 0 行六边形中心的 y
    rows: int = ROWS
    cols: int = COLS

    @property
    def hex_width(self) -> float:
        return SQRT3 * self.radius

    @property
    def total_width(self) -> float:
        # 偶数行最左点 ~ 奇数行最右点：cols 个格宽 + 半格错位
        return (self.cols + 0.5) * self.hex_width

    @property
    def total_height(self) -> float:
        return (self.rows - 1) * 1.5 * self.radius + 2 * self.radius

    @classmethod
    def fit(
        cls,
        width: float,
        height: float,
        rows: int = ROWS,
        cols: int = COLS,
        margin: float = 18.0,
    ) -> "HexLayout":
        """在给定宽高内求最大半径，使整块棋盘居中且不越界。"""
        avail_w = max(width - 2 * margin, 1.0)
        avail_h = max(height - 2 * margin, 1.0)
        r_from_w = avail_w / ((cols + 0.5) * SQRT3)
        r_from_h = avail_h / ((rows - 1) * 1.5 + 2)
        radius = max(min(r_from_w, r_from_h), 4.0)

        hex_w = SQRT3 * radius
        total_w = (cols + 0.5) * hex_w
        total_h = (rows - 1) * 1.5 * radius + 2 * radius
        origin_x = (width - total_w) / 2 + hex_w / 2
        origin_y = (height - total_h) / 2 + radius
        return cls(radius=radius, origin_x=origin_x, origin_y=origin_y, rows=rows, cols=cols)

    def center(self, row: int, col: int) -> tuple[float, float]:
        cx = self.origin_x + col * self.hex_width + (self.hex_width / 2 if row % 2 else 0.0)
        cy = self.origin_y + row * 1.5 * self.radius
        return cx, cy

    def vertices(self, row: int, col: int, scale: float = 1.0) -> list[tuple[float, float]]:
        """返回六边形六个顶点的坐标（尖顶朝上，按顺时针排列）。"""
        cx, cy = self.center(row, col)
        r = self.radius * scale
        return [
            (
                cx + r * math.cos(math.radians(60 * i - 90)),
                cy + r * math.sin(math.radians(60 * i - 90)),
            )
            for i in range(6)
        ]

    def point_in_hex(self, dx: float, dy: float) -> bool:
        """以六边形中心为原点的局部坐标点是否落在六边形内。"""
        dx = abs(dx)
        dy = abs(dy)
        if dy > self.radius:
            return False
        half_w = self.hex_width / 2
        if dy <= self.radius / 2:
            return dx <= half_w
        # 上下两个尖角区域：半宽随 dy 线性收窄
        half_w_at_dy = half_w * (self.radius - dy) / (self.radius / 2)
        return dx <= half_w_at_dy

    def contains_point(self, row: int, col: int, x: float, y: float) -> bool:
        cx, cy = self.center(row, col)
        return self.point_in_hex(x - cx, y - cy)

    def cell_at(self, x: float, y: float) -> tuple[int, int] | None:
        """给定棋盘内坐标，返回命中的格子 (row, col)；不在任何格子里返回 None。"""
        for row in range(self.rows):
            for col in range(self.cols):
                if self.contains_point(row, col, x, y):
                    return row, col
        return None
