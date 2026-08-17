"""Relational color-group and paired-panel extraction."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import product

Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _crop(grid: Grid, points: set[tuple[int, int]]) -> Grid:
    if not points:
        raise ValueError("empty crop")
    top, bottom = min(row for row, _ in points), max(row for row, _ in points)
    left, right = min(column for _, column in points), max(column for _, column in points)
    return tuple(tuple(grid[row][left : right + 1]) for row in range(top, bottom + 1))


def _geometry(grid: Grid, operation: str) -> Grid:
    if operation == "identity":
        return grid
    if operation == "rotate180":
        return tuple(tuple(reversed(row)) for row in reversed(grid))
    if operation == "reflect_rows":
        return tuple(reversed(grid))
    if operation == "reflect_columns":
        return tuple(tuple(reversed(row)) for row in grid)
    raise ValueError("unknown geometry")


def _panels(grid: Grid, axis: str) -> tuple[Grid, Grid]:
    if axis == "columns" and len(grid[0]) % 2 == 0:
        width = len(grid[0]) // 2
        return tuple(row[:width] for row in grid), tuple(row[width:] for row in grid)
    if axis == "rows" and len(grid) % 2 == 0:
        height = len(grid) // 2
        return grid[:height], grid[height:]
    raise ValueError("not evenly paired panels")


def _components(grid: Grid, background: int) -> tuple[frozenset[tuple[int, int]], ...]:
    remaining = {
        (row, column)
        for row in range(len(grid))
        for column in range(len(grid[0]))
        if grid[row][column] != background
    }
    result = []
    while remaining:
        seed = min(remaining)
        component = {seed}
        stack = [seed]
        remaining.remove(seed)
        while stack:
            row, column = stack.pop()
            for neighbor in (
                (row - 1, column),
                (row + 1, column),
                (row, column - 1),
                (row, column + 1),
            ):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    stack.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _combine(left: Grid, right: Grid, operation: str, background: int) -> Grid:
    result = []
    for left_row, right_row in zip(left, right):
        row = []
        for first, second in zip(left_row, right_row):
            if operation == "difference_left":
                value = first if first != second else background
            elif operation == "difference_right":
                value = second if first != second else background
            elif operation == "intersection":
                value = first if first == second else background
            elif operation == "union_left":
                value = first if first != background else second
            elif operation == "union_right":
                value = second if second != background else first
            else:
                raise ValueError("unknown panel operation")
            row.append(value)
        result.append(tuple(row))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class ExtractionCompositionProgram:
    strategy: str
    selector: str
    geometry: str = "identity"
    color_map: tuple[tuple[int, int], ...] = ()

    @property
    def structural_key(self) -> str:
        return f"extraction_composition:{self.strategy}:{self.selector}:{self.geometry}:{self.color_map}"

    @property
    def description_length(self) -> int:
        return 2 + (self.geometry != "identity") + len(self.color_map)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "color_group":
            counts = Counter(cell for row in grid for cell in row)
            background = 0 if 0 in counts else counts.most_common(1)[0][0]
            colors = [color for color in counts if color != background]
            if not colors:
                raise ValueError("no foreground colors")
            reverse = self.selector == "max_frequency"
            ranked = sorted(colors, key=lambda color: counts[color], reverse=reverse)
            if len(ranked) > 1 and counts[ranked[0]] == counts[ranked[1]]:
                raise ValueError("frequency rank not unique")
            color = ranked[0]
            points = {
                (row, column)
                for row in range(len(grid))
                for column in range(len(grid[0]))
                if grid[row][column] == color
            }
            result = _crop(grid, points)
        elif self.strategy.startswith("panels_"):
            axis = self.strategy.removeprefix("panels_")
            left, right = _panels(grid, axis)
            background = (
                0
                if any(0 in row for row in grid)
                else Counter(cell for row in grid for cell in row).most_common(1)[0][0]
            )
            result = _combine(left, right, self.selector, background)
        elif self.strategy == "component_group":
            counts = Counter(cell for row in grid for cell in row)
            background = 0 if 0 in counts else counts.most_common(1)[0][0]
            components = _components(grid, background)
            if len(components) < 2:
                raise ValueError("requires multiple components")
            sizes = [len(component) for component in components]
            if self.selector == "equal_size_group":
                frequencies = Counter(sizes)
                repeated_sizes = [size for size, count in frequencies.items() if count > 1]
                if len(repeated_sizes) != 1:
                    raise ValueError("requires one repeated component size")
                selected = [
                    component for component in components if len(component) == repeated_sizes[0]
                ]
            elif self.selector in {"all_smallest", "all_largest"}:
                extreme = min(sizes) if self.selector == "all_smallest" else max(sizes)
                selected = [component for component in components if len(component) == extreme]
                if len(selected) == len(components):
                    raise ValueError("component size is not selective")
            else:
                raise ValueError("unknown component group selector")
            points = set().union(*selected)
            result = _crop(grid, points)
        else:
            raise ValueError("unknown extraction strategy")
        result = _geometry(result, self.geometry)
        mapping = dict(self.color_map)
        return tuple(tuple(mapping.get(cell, cell) for cell in row) for row in result)


def _infer_mapping(
    values: tuple[Grid, ...], targets: tuple[Grid, ...]
) -> tuple[tuple[int, int], ...] | None:
    mapping: dict[int, int] = {}
    for value, target in zip(values, targets):
        if (len(value), len(value[0])) != (len(target), len(target[0])):
            return None
        for value_row, target_row in zip(value, target):
            for source, output in zip(value_row, target_row):
                prior = mapping.setdefault(source, output)
                if prior != output:
                    return None
    return tuple(sorted((source, output) for source, output in mapping.items() if source != output))


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[ExtractionCompositionProgram, ...]:
    candidates = []
    specifications = [
        *(("color_group", selector) for selector in ("min_frequency", "max_frequency")),
        *(
            (f"panels_{axis}", operation)
            for axis in ("rows", "columns")
            for operation in (
                "difference_left",
                "difference_right",
                "intersection",
                "union_left",
                "union_right",
            )
        ),
        *(
            ("component_group", selector)
            for selector in ("equal_size_group", "all_smallest", "all_largest")
        ),
    ]
    for (strategy, selector), geometry in product(
        specifications, ("identity", "rotate180", "reflect_rows", "reflect_columns")
    ):
        base = ExtractionCompositionProgram(strategy, selector, geometry)
        try:
            values = tuple(base.evaluate(source) for source, _ in training_pairs)
            mapping = _infer_mapping(values, tuple(_grid(target) for _, target in training_pairs))
            if mapping is None:
                continue
            program = ExtractionCompositionProgram(strategy, selector, geometry, mapping)
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                candidates.append(program)
        except (IndexError, ValueError):
            continue
    return tuple(
        sorted(candidates, key=lambda program: (program.description_length, program.structural_key))
    )
