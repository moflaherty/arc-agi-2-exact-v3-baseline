"""Task-agnostic scene selectors compiled into private fixed strategies."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from enum import Enum


Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


class Strategy(str, Enum):
    COLOR_MASK_RENDER = "color_mask_render"
    COLOR_MASK_TO_MODAL_OTHER = "color_mask_to_modal_other"
    COMPLETE_COMPONENT_RECTANGLE = "complete_component_rectangle"
    EXTRACT_UNIFORM_PANEL_RECTANGLE = "extract_uniform_panel_rectangle"
    SUMMARIZE_PANELS_BY_MODAL_NONZERO = "summarize_panels_by_modal_nonzero"


@dataclass(frozen=True, slots=True)
class SceneProgram:
    strategy: Strategy
    selected_color: int | None = None
    target_color: int | None = None
    background_color: int | None = None

    @property
    def structural_key(self) -> str:
        return ":".join((
            self.strategy.value,
            str(self.selected_color),
            str(self.target_color),
            str(self.background_color),
        ))

    @property
    def description_length(self) -> int:
        return 2


def _components(grid: Grid, color: int) -> tuple[frozenset[Point], ...]:
    unseen = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == color}
    result = []
    while unseen:
        seed = min(unseen)
        unseen.remove(seed)
        component = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if point in unseen:
                    unseen.remove(point)
                    component.add(point)
                    queue.append(point)
        result.append(frozenset(component))
    return tuple(result)


def _separators(grid: Grid) -> tuple[tuple[int, ...], tuple[int, ...]]:
    rows = tuple(row for row, values in enumerate(grid) if len(set(values)) == 1)
    columns = tuple(column for column in range(len(grid[0])) if len({row[column] for row in grid}) == 1)
    return rows, columns


def _slices(length: int, separators: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    bounds = (-1, *separators, length)
    return tuple((left + 1, right) for left, right in zip(bounds, bounds[1:]) if left + 1 < right)


def evaluate_scene_program(program: SceneProgram, grid: Grid) -> Grid:
    if type(program) is not SceneProgram:
        raise TypeError("program must be one exact SceneProgram")
    if program.strategy is Strategy.COLOR_MASK_RENDER:
        if any(type(value) is not int for value in (program.selected_color, program.target_color, program.background_color)):
            raise ValueError("color-mask strategy requires three exact colors")
        return tuple(tuple(program.target_color if cell == program.selected_color else program.background_color for cell in row) for row in grid)
    if program.strategy is Strategy.COLOR_MASK_TO_MODAL_OTHER:
        if type(program.selected_color) is not int or type(program.background_color) is not int:
            raise ValueError("dynamic color-mask strategy requires selected and background colors")
        counts = Counter(cell for row in grid for cell in row if cell != program.selected_color)
        if not counts:
            raise ValueError("dynamic color-mask strategy requires another input color")
        ranked = counts.most_common()
        if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
            raise ValueError("modal other color is tied")
        target = ranked[0][0]
        return tuple(tuple(target if cell == program.selected_color else program.background_color for cell in row) for row in grid)
    if program.strategy is Strategy.COMPLETE_COMPONENT_RECTANGLE:
        if type(program.selected_color) is not int or type(program.target_color) is not int:
            raise ValueError("rectangle completion requires exact selected and target colors")
        result = [list(row) for row in grid]
        changed = False
        for component in _components(grid, program.selected_color):
            rows = [row for row, _ in component]
            columns = [column for _, column in component]
            bounds = {(row, column) for row in range(min(rows), max(rows) + 1) for column in range(min(columns), max(columns) + 1)}
            if len(bounds) == len(component) + 1:
                row, column = next(iter(bounds - component))
                result[row][column] = program.target_color
                changed = True
        if not changed:
            raise ValueError("no one-cell component rectangle gap")
        return tuple(tuple(row) for row in result)
    rows, columns = _separators(grid)
    row_slices, column_slices = _slices(len(grid), rows), _slices(len(grid[0]), columns)
    if not row_slices or not column_slices:
        raise ValueError("strategy requires separator-defined panels")
    panels = {
        (panel_row, panel_column): tuple(tuple(grid[row][column] for column in range(c0, c1)) for row in range(r0, r1))
        for panel_row, (r0, r1) in enumerate(row_slices)
        for panel_column, (c0, c1) in enumerate(column_slices)
    }
    if program.strategy is Strategy.SUMMARIZE_PANELS_BY_MODAL_NONZERO:
        output = []
        for panel_row in range(len(row_slices)):
            output_row = []
            for panel_column in range(len(column_slices)):
                counts = Counter(cell for row in panels[(panel_row, panel_column)] for cell in row if cell != 0)
                if not counts:
                    raise ValueError("panel contains no nonzero color")
                ranked = counts.most_common()
                if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
                    raise ValueError("panel modal color is tied")
                output_row.append(ranked[0][0])
            output.append(tuple(output_row))
        return tuple(output)
    if program.strategy is Strategy.EXTRACT_UNIFORM_PANEL_RECTANGLE:
        uniform = {key: panel[0][0] for key, panel in panels.items() if len({cell for row in panel for cell in row}) == 1}
        if not uniform:
            raise ValueError("no uniform panels")
        selected_rows = [row for row, _ in uniform]
        selected_columns = [column for _, column in uniform]
        top, bottom, left, right = min(selected_rows), max(selected_rows), min(selected_columns), max(selected_columns)
        if len(uniform) != (bottom - top + 1) * (right - left + 1):
            raise ValueError("uniform panels do not form one exact rectangle")
        return tuple(tuple(uniform[(row, column)] for column in range(left, right + 1)) for row in range(top, bottom + 1))
    raise ValueError("unsupported scene strategy")
