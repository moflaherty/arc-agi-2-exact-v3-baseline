"""Bounded relational selectors for extracting an input subgrid."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _background(grid: Grid) -> int:
    # ARC's canonical canvas color is zero when present.  Modal fallback is
    # retained for the governed nonzero-background tasks.
    return 0 if any(0 in row for row in grid) else Counter(
        cell for row in grid for cell in row
    ).most_common(1)[0][0]


def _crop(grid: Grid, points: set[Point]) -> Grid:
    if not points:
        raise ValueError("cannot crop empty points")
    top, bottom = min(r for r, _ in points), max(r for r, _ in points)
    left, right = min(c for _, c in points), max(c for _, c in points)
    return tuple(tuple(grid[row][left : right + 1]) for row in range(top, bottom + 1))


def _components(grid: Grid, *, monochrome: bool) -> tuple[frozenset[Point], ...]:
    background = _background(grid)
    remaining = {(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell != background}
    result = []
    while remaining:
        seed = min(remaining)
        color = grid[seed[0]][seed[1]]
        remaining.remove(seed)
        points = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for neighbor in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if neighbor in remaining and (not monochrome or grid[neighbor[0]][neighbor[1]] == color):
                    remaining.remove(neighbor)
                    points.add(neighbor)
                    queue.append(neighbor)
        result.append(frozenset(points))
    return tuple(result)


def _bbox(component: frozenset[Point]) -> tuple[int, int, int, int]:
    return (
        min(r for r, _ in component), min(c for _, c in component),
        max(r for r, _ in component), max(c for _, c in component),
    )


def _select_component(grid: Grid, mode: str, monochrome: bool) -> frozenset[Point]:
    components = _components(grid, monochrome=monochrome)
    if not components:
        raise ValueError("no components")
    if mode == "nearest_non_singleton_to_singleton":
        markers = [item for item in components if len(item) == 1]
        objects = [item for item in components if len(item) > 1]
        if len(markers) != 1 or not objects:
            raise ValueError("requires one singleton marker")
        marker = next(iter(markers[0]))
        ranked = sorted(
            (min(abs(marker[0] - r) + abs(marker[1] - c) for r, c in item), item)
            for item in objects
        )
        if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
            raise ValueError("nearest component is not unique")
        return ranked[0][1]
    measures = []
    for item in components:
        top, left, bottom, right = _bbox(item)
        area = (bottom - top + 1) * (right - left + 1)
        density = len(item) / area
        horizontal = {(r, left + right - c) for r, c in item} == set(item)
        vertical = {(top + bottom - r, c) for r, c in item} == set(item)
        measure = {
            "size": len(item), "area": area, "density": density,
            "top": top, "left": left, "bottom": bottom, "right": right,
            "symmetry": int(horizontal) + int(vertical),
            "horizontal_symmetry": int(horizontal),
            "vertical_symmetry": int(vertical),
            "holes": area - len(item),
            "minority_cells": len(item) - max(
                Counter(grid[r][c] for r, c in item).values()
            ),
        }
        measures.append((measure, item))
    direction, name = mode.split("_", 1)
    reverse = direction == "max"
    ranked = sorted(measures, key=lambda row: row[0][name], reverse=reverse)
    if len(ranked) > 1 and ranked[0][0][name] == ranked[1][0][name]:
        raise ValueError("component rank is not unique")
    return ranked[0][1]


def _panel_spans(grid: Grid) -> tuple[tuple[int, int], tuple[int, int]]:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    rows = [r for r, values in enumerate(grid) if len(set(values)) == 1 and values[0] != background]
    columns = [c for c in range(len(grid[0])) if len({row[c] for row in grid}) == 1 and grid[0][c] != background]
    def spans(length: int, separators: list[int]) -> tuple[tuple[int, int], ...]:
        bounds = (-1, *separators, length)
        return tuple((a + 1, b) for a, b in zip(bounds, bounds[1:]) if a + 1 < b)
    row_spans, column_spans = spans(len(grid), rows), spans(len(grid[0]), columns)
    shapes = {(b - a, d - c) for a, b in row_spans for c, d in column_spans}
    if len(row_spans) * len(column_spans) <= 1 or len(shapes) != 1:
        raise ValueError("no regular panel layout")
    return row_spans, column_spans


@dataclass(frozen=True, slots=True)
class ExtractionProgram:
    strategy: str

    @property
    def structural_key(self) -> str:
        return f"subgrid_extraction:{self.strategy}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "unique_nonbackground_frequency_color":
            background = _background(grid)
            counts = Counter(cell for row in grid for cell in row if cell != background)
            frequencies = Counter(counts.values())
            selected = [color for color, count in counts.items() if frequencies[count] == 1]
            if len(selected) != 1:
                raise ValueError("requires one color with a unique frequency")
            return ((selected[0],),)
        if self.strategy == "unique_3x3_ring_color":
            background = _background(grid)
            candidates = []
            for color in sorted({cell for row in grid for cell in row} - {background}):
                components = [component for component in _components(grid, monochrome=True) if grid[next(iter(component))[0]][next(iter(component))[1]] == color]
                for component in components:
                    top, left, bottom, right = _bbox(component)
                    if (bottom - top, right - left) != (2, 2):
                        continue
                    ring = {
                        (row, column)
                        for row in range(top, bottom + 1)
                        for column in range(left, right + 1)
                        if row in (top, bottom) or column in (left, right)
                    }
                    if component == ring and grid[top + 1][left + 1] == background:
                        candidates.append(color)
            if len(candidates) != 1:
                raise ValueError("requires one 3x3 ring")
            color = candidates[0]
            return ((color, color, color), (color, background, color), (color, color, color))
        if self.strategy == "component_count_diagonal":
            background = _background(grid)
            colors = sorted({cell for row in grid for cell in row} - {background})
            if len(colors) != 1:
                raise ValueError("requires one foreground color")
            components = _components(grid, monochrome=True)
            size = len(components)
            if size < 2:
                raise ValueError("requires multiple components")
            color = colors[0]
            return tuple(
                tuple(color if row == column else background for column in range(size))
                for row in range(size)
            )
        if self.strategy == "duplicate_half_auto":
            for axis in ("columns", "rows"):
                try:
                    return ExtractionProgram(f"duplicate_half_{axis}").evaluate(grid)
                except ValueError:
                    pass
            raise ValueError("input has no duplicate half axis")
        if self.strategy == "marker_window_below":
            background = _background(grid)
            counts = Counter(cell for row in grid for cell in row if cell != background)
            markers = [
                (r, c) for r, row in enumerate(grid) for c, cell in enumerate(row)
                if cell != background and counts[cell] == 1
            ]
            if len(markers) != 1:
                raise ValueError("requires one singleton color marker")
            row, column = markers[0]
            if row + 3 >= len(grid) or column == 0 or column + 1 >= len(grid[0]):
                raise ValueError("marker window leaves canvas")
            return tuple(tuple(grid[r][column - 1 : column + 2]) for r in range(row + 1, row + 4))
        if self.strategy == "color_bbox_unique_horizontal_symmetry":
            background = _background(grid)
            matches = []
            for color in sorted({cell for row in grid for cell in row} - {background}):
                points = {(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell == color}
                candidate = _crop(grid, points)
                if candidate == tuple(tuple(reversed(row)) for row in candidate):
                    matches.append(candidate)
            if len(matches) != 1:
                raise ValueError("horizontal-symmetry color bbox is not unique")
            return matches[0]
        if self.strategy.startswith("foreground_component_unique_measure_"):
            measure = self.strategy.removeprefix("foreground_component_unique_measure_")
            components = _components(grid, monochrome=False)
            values = []
            for item in components:
                top, left, bottom, right = _bbox(item)
                area = (bottom - top + 1) * (right - left + 1)
                counts = Counter(grid[r][c] for r, c in item)
                value = {
                    "holes": area - len(item),
                    "minority_cells": len(item) - max(counts.values()),
                }[measure]
                values.append((value, item))
            frequencies = Counter(value for value, _ in values)
            selected = [item for value, item in values if frequencies[value] == 1]
            if len(selected) != 1:
                raise ValueError("unique measure does not select one component")
            return _crop(grid, set(selected[0]))
        if self.strategy.startswith("foreground_component_"):
            component = _select_component(grid, self.strategy.removeprefix("foreground_component_"), False)
            return _crop(grid, set(component))
        if self.strategy.startswith("monochrome_component_"):
            component = _select_component(grid, self.strategy.removeprefix("monochrome_component_"), True)
            return _crop(grid, set(component))
        if self.strategy.startswith("duplicate_half_"):
            axis = self.strategy.removeprefix("duplicate_half_")
            if axis == "columns" and len(grid[0]) % 2 == 0:
                width = len(grid[0]) // 2
                left = tuple(row[:width] for row in grid)
                right = tuple(row[width:] for row in grid)
                if left == right:
                    return left
            if axis == "rows" and len(grid) % 2 == 0:
                top, bottom = grid[: len(grid) // 2], grid[len(grid) // 2 :]
                if top == bottom:
                    return top
            raise ValueError("input is not duplicated halves")
        if self.strategy.startswith("foreground_bbox_quadrant_"):
            background = _background(grid)
            points = {(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell != background}
            bbox = _crop(grid, points)
            if len(bbox) % 2 or len(bbox[0]) % 2:
                raise ValueError("bbox is not quarterable")
            h, w = len(bbox) // 2, len(bbox[0]) // 2
            quadrant = self.strategy.removeprefix("foreground_bbox_quadrant_")
            return {
                "top_left": tuple(row[:w] for row in bbox[:h]),
                "top_right": tuple(row[w:] for row in bbox[:h]),
                "bottom_left": tuple(row[:w] for row in bbox[h:]),
                "bottom_right": tuple(row[w:] for row in bbox[h:]),
            }[quadrant]
        if self.strategy.startswith("panel_"):
            mode = self.strategy.removeprefix("panel_")
            row_spans, column_spans = _panel_spans(grid)
            panels = [
                tuple(tuple(grid[r][left:right]) for r in range(top, bottom))
                for top, bottom in row_spans for left, right in column_spans
            ]
            scored = []
            for panel in panels:
                counts = Counter(cell for row in panel for cell in row)
                background = 0 if 0 in counts else counts.most_common(1)[0][0]
                score = {
                    "max_foreground": sum(count for color, count in counts.items() if color != background),
                    "min_foreground": sum(count for color, count in counts.items() if color != background),
                    "max_distinct": len(counts), "min_distinct": len(counts),
                    "max_repeat": max((count for color, count in counts.items() if color != background), default=0),
                    "min_repeat": max((count for color, count in counts.items() if color != background), default=0),
                }[mode]
                scored.append((score, panel))
            reverse = mode.startswith("max_")
            ranked = sorted(scored, key=lambda row: row[0], reverse=reverse)
            if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
                raise ValueError("panel rank is not unique")
            return ranked[0][1]
        raise ValueError("unknown extraction strategy")


def search(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[ExtractionProgram, ...]:
    strategies = [
        "unique_nonbackground_frequency_color", "unique_3x3_ring_color", "component_count_diagonal",
        "duplicate_half_columns", "duplicate_half_rows", "duplicate_half_auto",
        "marker_window_below", "color_bbox_unique_horizontal_symmetry",
        "foreground_component_unique_measure_holes",
        "foreground_component_unique_measure_minority_cells",
    ]
    strategies.extend(f"foreground_bbox_quadrant_{name}" for name in ("top_left", "top_right", "bottom_left", "bottom_right"))
    for prefix in ("foreground_component", "monochrome_component"):
        strategies.append(f"{prefix}_nearest_non_singleton_to_singleton")
        for direction in ("min", "max"):
            for measure in (
                "size", "area", "density", "top", "left", "bottom", "right",
                "symmetry", "horizontal_symmetry", "vertical_symmetry", "holes",
                "minority_cells",
            ):
                strategies.append(f"{prefix}_{direction}_{measure}")
    strategies.extend(f"panel_{name}" for name in ("max_foreground", "min_foreground", "max_distinct", "min_distinct", "max_repeat", "min_repeat"))
    exact = []
    for strategy in strategies:
        program = ExtractionProgram(strategy)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                exact.append(program)
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    return tuple(exact)
