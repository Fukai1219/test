"""主窗口：编辑页（左上角仓库/保存/修改/返回 + 左侧棋子面板 + 右侧三阶段棋盘）+ 仓库页（阵容条目）。"""
from __future__ import annotations

from collections import Counter

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from board_widget import SPECIAL_UNIT_NAME, BoardWidget
from data import KDA_TRAIT, load_units
from lineup_store import LineupStore
from synergy_bar import SynergyBar
from trait_filter import TraitFilterPopup
from unit_palette import UnitPaletteWidget
from warehouse_page import WarehousePage

STAGE_NAMES = ("第一阶段", "第二阶段", "第三阶段")

PAGE_EDITOR = 0
PAGE_WAREHOUSE = 1


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("金铲铲阵容编辑器 · 棋盘 MVP")
        self.resize(1180, 680)
        self.setMinimumSize(900, 520)

        self._units = load_units()
        self._units_by_name = {u.name: u for u in self._units}
        traits_by_name = {u.name: u.traits for u in self._units}
        costs_by_name = {u.name: u.cost for u in self._units}

        # 羁绊筛选可选列表：只显示在棋子池出现超过一次的羁绊（按出现次数降序）
        trait_counts = Counter(t for u in self._units for t in u.traits)
        self._trait_choices = [
            t for t, n in sorted(trait_counts.items(), key=lambda kv: (-kv[1], kv[0])) if n > 1
        ]
        self._trait_filter: str | None = None

        # 阵容仓库（软件内部 JSON 文件）：当前编辑关联的条目 id（「覆盖原保存」的目标）
        self._store = LineupStore()
        self._current_entry_id: str | None = None

        # ---- 左侧：棋子选择面板 ----
        self.unit_palette = UnitPaletteWidget()
        self.unit_palette.setFixedWidth(280)
        self.unit_palette.unitClicked.connect(self._on_unit_clicked)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 6, 10)

        # 左上角：仓库 / 保存；从仓库点开条目后，在其下方出现「返回」
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.warehouse_button = QPushButton("仓库")
        self.warehouse_button.clicked.connect(self._open_warehouse)
        self.save_button = QPushButton("保存")
        self.save_button.clicked.connect(self._on_save_clicked)
        self.modify_button = QPushButton("修改")
        self.modify_button.setEnabled(False)  # 没有关联的仓库条目时不可用
        self.modify_button.clicked.connect(self._on_modify_clicked)
        top_row.addWidget(self.warehouse_button)
        top_row.addWidget(self.save_button)
        top_row.addWidget(self.modify_button)
        top_row.addStretch(1)
        left_layout.addLayout(top_row)

        self.back_button = QPushButton("← 返回")
        self.back_button.setVisible(False)
        self.back_button.clicked.connect(self._on_back_to_warehouse)
        left_layout.addWidget(self.back_button)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        left_layout.addWidget(self.title_label)

        # 搜索框：按棋子名筛选；右侧为羁绊筛选下拉
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("搜索棋子名…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._apply_filters)

        self.trait_button = QPushButton("羁绊 ▾")
        self.trait_button.setMinimumWidth(88)
        self.trait_button.clicked.connect(self._show_trait_popup)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        search_row.addWidget(self.search_box, 1)
        search_row.addWidget(self.trait_button)
        left_layout.addLayout(search_row)

        self.trait_popup = TraitFilterPopup(self)
        self.trait_popup.traitChosen.connect(self._on_trait_chosen)

        left_layout.addWidget(self.unit_palette, 1)

        hint = QLabel("点击棋子自动放到第一个空位（重复点击升星），或拖拽到棋盘指定格子；棋盘上的棋子可拖动换位；右键棋子可移除。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        left_layout.addWidget(hint)

        # ---- 右侧：阶段页签 + 三块独立棋盘 + 下方羁绊条 ----
        self.stage_tabs = QTabBar()
        self.board_stack = QStackedWidget()
        self.boards: list[BoardWidget] = []
        for _ in STAGE_NAMES:
            board = BoardWidget()
            board.set_unit_traits(traits_by_name)
            board.set_unit_costs(costs_by_name)
            board.placementsChanged.connect(self._on_board_changed)
            self.board_stack.addWidget(board)
            self.boards.append(board)

        self.synergy_bar = SynergyBar()

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(4, 8, 6, 8)
        right_layout.setSpacing(6)
        right_layout.addWidget(self.stage_tabs)
        right_layout.addWidget(self.board_stack, 1)
        right_layout.addWidget(self.synergy_bar)

        editor_page = QWidget()
        root = QHBoxLayout(editor_page)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_panel)
        root.addWidget(right_panel, 1)

        # ---- 页面栈：0=编辑页，1=仓库页 ----
        self.pages = QStackedWidget()
        self.pages.addWidget(editor_page)
        self.warehouse_page = WarehousePage()
        self.warehouse_page.set_costs(costs_by_name)
        self.warehouse_page.entryClicked.connect(self._on_lineup_entry_clicked)
        self.warehouse_page.backToEditorRequested.connect(self._on_back_to_editor)
        self.warehouse_page.entryDeleteRequested.connect(self._on_lineup_delete_requested)
        self.pages.addWidget(self.warehouse_page)
        self.setCentralWidget(self.pages)

        self.stage_tabs.currentChanged.connect(self._on_stage_changed)
        for name in STAGE_NAMES:
            self.stage_tabs.addTab(name)
        self._update_stage_tabs()
        self._refresh_synergy()
        self._apply_filters()

    @property
    def board(self) -> BoardWidget:
        """当前页签对应的棋盘。"""
        index = self.stage_tabs.currentIndex()
        if 0 <= index < len(self.boards):
            return self.boards[index]
        return self.boards[0]

    # ---------- 左侧筛选 ----------

    def _apply_filters(self, *_args) -> None:
        keyword = self.search_box.text().strip().lower()
        units = [
            u
            for u in self._units
            if (not keyword or keyword in u.name.lower())
            and (self._trait_filter is None or self._trait_filter in u.traits)
        ]
        # 羁绊筛选时隐藏费用分组标题，但棋子仍按 1→7 费用依次排列
        self.unit_palette.set_units(units, show_headers=self._trait_filter is None)
        if self._trait_filter is None:
            self.title_label.setText(f"S19 棋子（{len(units)} 个）")
        else:
            self.title_label.setText(f"S19 棋子 · {self._trait_filter}（{len(units)} 个）")

    # ---------- 羁绊筛选下拉 ----------

    def _show_trait_popup(self) -> None:
        self.trait_popup.rebuild(self._trait_choices, self._trait_filter)
        pos = self.trait_button.mapToGlobal(QPoint(0, self.trait_button.height() + 2))
        self.trait_popup.move(pos)
        self.trait_popup.show()

    def _on_trait_chosen(self, trait) -> None:
        self._trait_filter = trait if trait else None
        self.trait_button.setText(f"{self._trait_filter} ▾" if self._trait_filter else "羁绊 ▾")
        self._apply_filters()

    # ---------- 棋盘 / 页签 ----------

    def _on_unit_clicked(self, name: str) -> None:
        self.board.place_next(name)

    def _on_board_changed(self) -> None:
        self._update_stage_tabs()
        self._refresh_synergy()

    def _on_stage_changed(self, index: int) -> None:
        self.board_stack.setCurrentIndex(index)
        self._refresh_synergy()

    def _update_stage_tabs(self) -> None:
        for i, name in enumerate(STAGE_NAMES):
            if i < len(self.boards):
                self.stage_tabs.setTabText(i, f"{name}（{self.boards[i].player_unit_count()} 人）")

    # ---------- 羁绊统计（棋盘正下方横排） ----------

    def _refresh_synergy(self) -> None:
        counter: Counter[str] = Counter()
        for placed in self.board.placements().values():
            unit = self._units_by_name.get(placed.name)
            if unit is None:
                continue
            for trait in unit.traits:
                # K/DA 特殊化：按场上 K/DA 棋子的总星级计数（三个三星 = 9），其余羁绊按棋子个数
                counter[trait] += placed.stars if trait == KDA_TRAIT else 1
        ordered = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        self.synergy_bar.set_stats(ordered)

    # ---------- 仓库 / 保存 / 返回 ----------

    def _open_warehouse(self) -> None:
        """点「仓库」：跳到仓库页面并刷新条目列表。"""
        self.warehouse_page.set_lineups(self._store.lineups())
        self.pages.setCurrentIndex(PAGE_WAREHOUSE)
        self._reset_save_button()  # 离开编辑页 → 本次「已保存」交互结束

    def _on_back_to_editor(self) -> None:
        """仓库页左上角的「← 返回编辑」：回到棋盘编辑页。"""
        self.pages.setCurrentIndex(PAGE_EDITOR)
        self._reset_save_button()

    def _on_back_to_warehouse(self) -> None:
        """编辑页左上角的「← 返回」：回到刚才点击阵容的仓库页面。"""
        self.back_button.setVisible(False)
        self._open_warehouse()

    def _collect_boards_payload(self) -> list[dict]:
        """当前三个棋盘的棋子站位快照（装备系统未实现，equipments 先留空列表）。"""
        boards: list[dict] = []
        for board in self.boards:
            units = [
                {
                    "row": row,
                    "col": col,
                    "name": unit.name,
                    "stars": unit.stars,
                    "equipments": [],
                }
                for (row, col), unit in sorted(board.placements().items())
                if unit.name != SPECIAL_UNIT_NAME  # 地狱偶像由摇滚恶魔羁绊自动生成，不入库
            ]
            boards.append({"units": units})
        return boards

    def _update_modify_button(self) -> None:
        """「修改」只在当前编辑关联了仓库条目（从仓库打开 / 刚保存过）时可用。"""
        self.modify_button.setEnabled(self._current_entry_id is not None)

    def _on_save_clicked(self) -> None:
        """点「保存」：不弹窗，直接新建一个仓库条目（不覆盖原条目）；随后按钮变「已保存」并不再响应。"""
        if not self.save_button.isEnabled():
            return
        entry = self._store.add(self._collect_boards_payload())
        self._current_entry_id = entry["id"]
        self._update_modify_button()
        self._mark_saved()

    def _mark_saved(self) -> None:
        """保存成功后：按钮变「已保存」并禁用（此次页面交互中不再响应）。"""
        self.save_button.setText("已保存")
        self.save_button.setEnabled(False)

    def _reset_save_button(self) -> None:
        """切页/打开其他阵容时把保存按钮复位为「保存」。"""
        self.save_button.setText("保存")
        self.save_button.setEnabled(True)

    def _on_lineup_delete_requested(self, lineup_id: str) -> None:
        """仓库条目点「删除」：移除条目并刷新仓库列表。"""
        if not self._store.remove(lineup_id):
            return
        if self._current_entry_id == lineup_id:
            self._current_entry_id = None
            self._update_modify_button()
        self.warehouse_page.set_lineups(self._store.lineups())

    def _on_modify_clicked(self) -> None:
        """点「修改」：覆盖保存到当前关联的原阵容条目（无关联则忽略）。"""
        if self._current_entry_id is None:
            return
        entry = self._store.update(self._current_entry_id, self._collect_boards_payload())
        if entry is None:
            self._current_entry_id = None
            self._update_modify_button()

    def _on_lineup_entry_clicked(self, lineup_id: str) -> None:
        """仓库里点条目 → 把三阶段棋盘恢复到该阵容，回编辑页并显示「返回」。"""
        entry = self._store.get(lineup_id)
        if entry is None:
            return
        self._reset_save_button()
        boards_data = entry.get("boards") or []
        for i, board in enumerate(self.boards):
            board.clear_units()
            units = boards_data[i].get("units", []) if i < len(boards_data) else []
            for unit in sorted(units, key=lambda u: (int(u.get("row", 0)), int(u.get("col", 0)))):
                name = str(unit.get("name", ""))
                if not name:
                    continue
                board.place_unit(
                    int(unit.get("row", 0)),
                    int(unit.get("col", 0)),
                    name,
                    int(unit.get("stars", 1)),
                )
        self._current_entry_id = lineup_id
        self._update_modify_button()
        self.back_button.setVisible(True)
        self.pages.setCurrentIndex(PAGE_EDITOR)
