"""数据层：棋子（Unit）模型与 S19 赛季棋子名单加载。

名单数据在 Program/data/units_s19.json，每项 {id, name, cost, traits}；
改名单只需编辑该 JSON，无需改代码。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "units_s19.json"

KDA_TRAIT = "K/DA"  # K/DA 羁绊按场上 K/DA 棋子的总星级计数（不是棋子个数）


@dataclass(frozen=True)
class Unit:
    """一个棋子。id 唯一标识，name 用于界面显示，cost 为费用（1-5、7），traits 为所属羁绊。"""

    id: str
    name: str
    cost: int = 1
    traits: tuple[str, ...] = ()


def load_units(path: Path | None = None) -> list[Unit]:
    """从 JSON 读取棋子名单；文件缺失或格式不对时打印原因并返回空列表。"""
    file_path = path or DATA_FILE
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        units = [
            Unit(
                id=str(item["id"]).strip(),
                name=str(item["name"]).strip(),
                cost=int(item.get("cost", 1)),
                traits=tuple(str(t).strip() for t in item.get("traits", []) if str(t).strip()),
            )
            for item in raw["units"]
        ]
        units = [u for u in units if u.id and u.name]
        if not units:
            print(f"[data] {file_path} 里没有有效棋子数据")
        return units
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"[data] 读取棋子数据失败（{exc}）：{file_path}")
        return []


def format_unit_tooltip(unit: Unit) -> str:
    """左侧棋子面板的悬停提示：名称、费用、羁绊。"""
    traits = "、".join(unit.traits) if unit.traits else "无"
    return f"{unit.name}（{unit.cost} 费）\n羁绊：{traits}"
