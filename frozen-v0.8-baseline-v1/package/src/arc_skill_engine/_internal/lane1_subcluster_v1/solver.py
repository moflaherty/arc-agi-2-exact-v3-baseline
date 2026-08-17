"""Bounded relational strategies composed from existing component and region concepts."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _modal_background(grid: Grid) -> int:
    ranked = Counter(cell for row in grid for cell in row).most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        raise ValueError("modal background tied")
    return ranked[0][0]


def _components(grid: Grid, color: int) -> tuple[frozenset[Point], ...]:
    remaining = {
        (row, column)
        for row in range(len(grid))
        for column in range(len(grid[0]))
        if grid[row][column] == color
    }
    result = []
    while remaining:
        seed = remaining.pop()
        component = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if point in remaining:
                    remaining.remove(point)
                    component.add(point)
                    queue.append(point)
        result.append(frozenset(component))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class RelationalProgram:
    strategy: str

    @property
    def structural_key(self) -> str:
        return f"relational:{self.strategy}"

    @property
    def description_length(self) -> int:
        return 3

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "remove_nonbackground_singletons":
            return _remove_singletons(grid)
        if self.strategy == "extend_region_marker_short_axis":
            return _extend_region_markers(grid)
        if self.strategy == "remove_singletons_then_extend_marker":
            return _extend_region_markers(_remove_singletons(grid))
        if self.strategy == "extend_marker_then_remove_singletons":
            return _remove_singletons(_extend_region_markers(grid))
        raise ValueError("unknown relational strategy")


def _remove_singletons(grid: Grid) -> Grid:
    background = _modal_background(grid)
    result = [list(row) for row in grid]
    changed = False
    for color in sorted({cell for row in grid for cell in row} - {background}):
        components = _components(grid, color)
        if not any(len(component) > 1 for component in components):
            continue
        for component in components:
            if len(component) == 1:
                row, column = next(iter(component))
                result[row][column] = background
                changed = True
    if not changed:
        raise ValueError("no supported singleton distractors")
    return tuple(tuple(row) for row in result)


def _extend_region_markers(grid: Grid) -> Grid:
    result = [list(row) for row in grid]
    changed = False
    for color in sorted({cell for row in grid for cell in row}):
        for component in _components(grid, color):
            top, bottom = min(row for row, _ in component), max(row for row, _ in component)
            left, right = min(column for _, column in component), max(column for _, column in component)
            region = {
                (row, column)
                for row in range(top, bottom + 1)
                for column in range(left, right + 1)
            }
            holes = region - set(component)
            hole_colors = {grid[row][column] for row, column in holes}
            if not holes or len(hole_colors) != 1 or len(holes) >= len(region) // 2:
                continue
            marker = next(iter(hole_colors))
            height, width = bottom - top + 1, right - left + 1
            if width >= height:
                selected = {
                    (row, column)
                    for _, column in holes
                    for row in range(top, bottom + 1)
                }
            else:
                selected = {
                    (row, column)
                    for row, _ in holes
                    for column in range(left, right + 1)
                }
            for row, column in selected:
                if result[row][column] == color:
                    result[row][column] = marker
                    changed = True
    if not changed:
        raise ValueError("no region marker extension")
    return tuple(tuple(row) for row in result)


def search(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[RelationalProgram, ...]:
    programs = []
    for strategy in (
        "remove_nonbackground_singletons",
        "extend_region_marker_short_axis",
        "remove_singletons_then_extend_marker",
        "extend_marker_then_remove_singletons",
    ):
        program = RelationalProgram(strategy)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                programs.append(program)
        except (TypeError, ValueError):
            continue
    return tuple(programs)
