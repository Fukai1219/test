"""数据层：棋子（Unit）模型与 S19 赛季示例数据加载。

后续替换完整名单：编辑 Program/data/units_s19.json，
保持 units 数组每项的 {id, name, cost} 结构即可，无需改代码。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "units_s19.json"


@dataclass(frozen=True)
class Unit:
    """一个棋子。id 唯一标识，name 用于界面显示，cost 留给后续费用/羁绊功能。"""

    id: str
    name: str
    cost: int = 1


# 与 units_s19.json 初始内容一致的兜底示例数据（数据文件缺失或损坏时使用）
_DEFAULT_UNITS: list[tuple[str, str, int]] = [
    ("garen", "盖伦", 1),
    ("lux", "拉克丝", 1),
    ("jinx", "金克丝", 1),
    ("vi", "蔚", 1),
    ("caitlyn", "凯特琳", 1),
    ("ekko", "艾克", 1),
    ("kaisa", "卡莎", 1),
    ("talon", "泰隆", 1),
    ("jayce", "杰斯", 2),
    ("viktor", "维克托", 2),
    ("camille", "卡蜜尔", 2),
    ("sejuani", "瑟庄妮", 2),
    ("braum", "布隆", 2),
    ("sivir", "希维尔", 2),
    ("ahri", "阿狸", 2),
    ("shen", "慎", 2),
    ("yasuo", "亚索", 3),
    ("riven", "锐雯", 3),
    ("zed", "劫", 3),
    ("akali", "阿卡丽", 3),
    ("yone", "永恩", 3),
    ("ezreal", "伊泽瑞尔", 3),
    ("senna", "赛娜", 3),
    ("morgana", "莫甘娜", 4),
    ("seraphine", "萨勒芬妮", 4),
    ("urgot", "厄加特", 4),
    ("singed", "辛吉德", 4),
    ("sion", "塞恩", 4),
    ("darius", "德莱厄斯", 5),
    ("galio", "加里奥", 5),
]


def load_units(path: Path | None = None) -> list[Unit]:
    """从 JSON 加载棋子列表；文件缺失或格式不对时回退到内置示例。"""
    file_path = path or DATA_FILE
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        units = [
            Unit(
                id=str(item["id"]).strip(),
                name=str(item["name"]).strip(),
                cost=int(item.get("cost", 1)),
            )
            for item in raw["units"]
        ]
        units = [u for u in units if u.id and u.name]
        if units:
            return units
        print(f"[data] {file_path} 里没有有效棋子数据，回退到内置示例")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"[data] 读取棋子数据失败（{exc}），回退到内置示例")
    return [Unit(*row) for row in _DEFAULT_UNITS]
