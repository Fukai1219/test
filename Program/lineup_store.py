"""阵容仓库存储：三阶段棋盘快照的读取/保存，数据存在软件内部 Program/data/lineups.json。

存储结构：
{
  "lineups": [
    {
      "id": "lineup-001",
      "name": "阵容 1",
      "saved_at": "2026-12-24 10:00:00",
      "boards": [
        {"units": [{"row": 0, "col": 0, "name": "伊莉丝", "stars": 2, "equipments": []}, ...]},
        {"units": [...]},
        {"units": [...]}
      ]
    }
  ]
}
"""
from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "lineups.json"
STAGE_COUNT = 3


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class LineupStore:
    """仓库条目列表 + 软件内部 JSON 文件持久化。"""

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path) if path is not None else DATA_FILE
        self._lineups: list[dict] = []
        self.reload()

    @property
    def path(self) -> Path:
        return self._path

    def reload(self) -> None:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            lineups = raw.get("lineups", [])
            self._lineups = [x for x in lineups if isinstance(x, dict)]
        except (OSError, ValueError, TypeError, AttributeError):
            self._lineups = []

    def _flush(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"lineups": self._lineups}
        self._path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def lineups(self) -> list[dict]:
        return copy.deepcopy(self._lineups)

    def get(self, lineup_id: str) -> dict | None:
        for entry in self._lineups:
            if entry.get("id") == lineup_id:
                return copy.deepcopy(entry)
        return None

    def _next_id_and_name(self) -> tuple[str, str]:
        max_seq = 0
        for entry in self._lineups:
            ident = str(entry.get("id", ""))
            if ident.startswith("lineup-") and ident[len("lineup-") :].isdigit():
                max_seq = max(max_seq, int(ident[len("lineup-") :]))
        seq = max_seq + 1
        return f"lineup-{seq:03d}", f"阵容 {seq}"

    def add(self, boards: list[dict]) -> dict:
        """新建仓库条目。boards = [{"units": [...]}, {"units": [...]}, {"units": [...]}]"""
        lineup_id, name = self._next_id_and_name()
        entry = {"id": lineup_id, "name": name, "saved_at": _now(), "boards": boards}
        self._lineups.append(entry)
        self._flush()
        return copy.deepcopy(entry)

    def update(self, lineup_id: str, boards: list[dict]) -> dict | None:
        """覆盖已有条目的三阶段快照；找不到返回 None。"""
        for entry in self._lineups:
            if entry.get("id") == lineup_id:
                entry["boards"] = boards
                entry["saved_at"] = _now()
                self._flush()
                return copy.deepcopy(entry)
        return None

    def remove(self, lineup_id: str) -> bool:
        """删除条目并写盘；不存在返回 False。"""
        before = len(self._lineups)
        self._lineups = [e for e in self._lineups if e.get("id") != lineup_id]
        if len(self._lineups) == before:
            return False
        self._flush()
        return True
