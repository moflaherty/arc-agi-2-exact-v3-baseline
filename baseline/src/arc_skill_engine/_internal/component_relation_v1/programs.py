"""Infer bounded component actions from training deltas.

Selectors are relational properties recomputed for each grid.  Programs never
retain task identities, coordinates, or expected test values.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from itertools import combinations

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class _Component:
    color: int
    points: frozenset[Point]


def _components(grid: Grid, background: int) -> tuple[_Component, ...]:
    result: list[_Component] = []
    colors = sorted({cell for row in grid for cell in row} - {background})
    for color in colors:
        remaining = {
            (row, column)
            for row, values in enumerate(grid)
            for column, cell in enumerate(values)
            if cell == color
        }
        while remaining:
            seed = min(remaining)
            remaining.remove(seed)
            points = {seed}
            queue = deque((seed,))
            while queue:
                row, column = queue.popleft()
                for neighbor in (
                    (row - 1, column),
                    (row + 1, column),
                    (row, column - 1),
                    (row, column + 1),
                ):
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        points.add(neighbor)
                        queue.append(neighbor)
            result.append(_Component(color, frozenset(points)))
    return tuple(result)


def _rank(values: list[int], index: int) -> str:
    distinct = sorted(set(values))
    if len(distinct) == 1:
        return "only"
    if values[index] == distinct[0]:
        return "min"
    if values[index] == distinct[-1]:
        return "max"
    return "middle"


def _features(grid: Grid, components: tuple[_Component, ...]) -> tuple[dict[str, str], ...]:
    sizes = [len(component.points) for component in components]
    areas = []
    for component in components:
        rows = [row for row, _ in component.points]
        columns = [column for _, column in component.points]
        areas.append((max(rows) - min(rows) + 1) * (max(columns) - min(columns) + 1))
    rows = []
    for index, component in enumerate(components):
        point_rows = {row for row, _ in component.points}
        point_columns = {column for _, column in component.points}
        rows.append(
            {
                "area_rank": _rank(areas, index),
                "shape": "solid" if sizes[index] == areas[index] else "non_solid",
                "size_class": "singleton" if sizes[index] == 1 else "multiple",
                "size_rank": _rank(sizes, index),
                "span": (
                    "horizontal"
                    if len(point_rows) < len(point_columns)
                    else "vertical"
                    if len(point_columns) < len(point_rows)
                    else "square"
                ),
                "touches_border": str(
                    any(
                        row in {0, len(grid) - 1}
                        or column in {0, len(grid[0]) - 1}
                        for row, column in component.points
                    )
                ).lower(),
            }
        )
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class ComponentRelationProgram:
    action: str
    predicates: tuple[tuple[str, str], ...]

    @property
    def structural_key(self) -> str:
        selector = ",".join(f"{name}={value}" for name, value in self.predicates)
        return f"component_relation:{self.action}:{selector}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
        components = _components(grid, background)
        selected = [
            component
            for component, features in zip(components, _features(grid, components))
            if all(features.get(name) == expected for name, expected in self.predicates)
        ]
        if not selected:
            raise ValueError("selector matched no components")
        result = [list(row) for row in grid]
        if self.action == "delete":
            for component in selected:
                for row, column in component.points:
                    result[row][column] = background
        elif self.action == "move_own_height_up":
            destinations: list[tuple[_Component, frozenset[Point]]] = []
            for component in selected:
                point_rows = [row for row, _ in component.points]
                height = max(point_rows) - min(point_rows) + 1
                points = frozenset((row - height, column) for row, column in component.points)
                if any(row < 0 for row, _ in points):
                    raise ValueError("translation leaves the canvas")
                destinations.append((component, points))
            for component, _ in destinations:
                for row, column in component.points:
                    result[row][column] = background
            for component, points in destinations:
                for row, column in points:
                    if result[row][column] not in {background, component.color}:
                        raise ValueError("translation overlaps foreground")
                    result[row][column] = component.color
        else:
            raise ValueError("unknown component action")
        output = tuple(tuple(row) for row in result)
        if output == grid:
            raise ValueError("program made no change")
        return output


def _selectors(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[tuple[tuple[str, str], ...], ...]:
    shared: set[tuple[str, str]] | None = None
    for source, target in training_pairs:
        grid, expected = _grid(source), _grid(target)
        if (len(grid), len(grid[0])) != (len(expected), len(expected[0])):
            return ()
        background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
        components = _components(grid, background)
        features = _features(grid, components)
        changed = {
            (row, column)
            for row, values in enumerate(grid)
            for column, cell in enumerate(values)
            if cell != expected[row][column]
        }
        implicated = []
        for component, row in zip(components, features):
            top = min(point[0] for point in component.points)
            bottom = max(point[0] for point in component.points)
            left = min(point[1] for point in component.points)
            right = max(point[1] for point in component.points)
            if component.points & changed or any(
                top <= changed_row <= bottom and left <= changed_column <= right
                for changed_row, changed_column in changed
            ):
                implicated.append(row)
        if not implicated:
            return ()
        atoms = set.intersection(
            *({(name, feature) for name, feature in row.items()} for row in implicated)
        )
        shared = atoms if shared is None else shared & atoms
    ordered = sorted(shared or set())
    selectors = [((name, value),) for name, value in ordered]
    selectors.extend(
        tuple(pair)
        for pair in combinations(ordered, 2)
        if pair[0][0] != pair[1][0]
    )
    return tuple(selectors)


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[ComponentRelationProgram, ...]:
    """Return only programs that reproduce every training target exactly."""
    exact = []
    for predicates in _selectors(training_pairs):
        for action in ("delete", "move_own_height_up"):
            program = ComponentRelationProgram(action, predicates)
            try:
                if all(
                    program.evaluate(source) == _grid(target)
                    for source, target in training_pairs
                ):
                    exact.append(program)
            except (IndexError, TypeError, ValueError):
                pass
    # A single minimum-description-length selector prevents broader and narrower
    # training-equivalent selectors from manufacturing test-time ambiguity.
    return tuple(
        sorted(
            exact,
            key=lambda program: (len(program.predicates), program.structural_key),
        )[:1]
    )
