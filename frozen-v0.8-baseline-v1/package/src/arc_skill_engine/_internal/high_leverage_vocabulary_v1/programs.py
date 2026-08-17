"""Bounded training-exact compositions over Issue #1437 vocabulary."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

from arc_skill_engine._internal.development_vocabulary_v3.model import ShapeTransform
from arc_skill_engine._internal.development_vocabulary_v3.scene_queries import (
    canonical_shape_signature,
)

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    grid = tuple(tuple(row) for row in value)
    if not grid or not grid[0] or any(len(row) != len(grid[0]) for row in grid):
        raise ValueError("grid must be nonempty and rectangular")
    if any(any(type(cell) is not int for cell in row) for row in grid):
        raise TypeError("grid cells must be exact integers")
    return grid


def _background(grid: Grid) -> int:
    return (
        0
        if any(0 in row for row in grid)
        else Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    )


@dataclass(frozen=True, slots=True)
class _Component:
    points: frozenset[Point]

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        return (
            min(row for row, _ in self.points),
            max(row for row, _ in self.points) + 1,
            min(column for _, column in self.points),
            max(column for _, column in self.points) + 1,
        )


def _components(grid: Grid, mode: str) -> tuple[_Component, ...]:
    background = _background(grid)
    remaining = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    }
    result: list[_Component] = []
    while remaining:
        seed = min(remaining)
        seed_color = grid[seed[0]][seed[1]]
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
                if neighbor in remaining and (
                    mode == "foreground" or grid[neighbor[0]][neighbor[1]] == seed_color
                ):
                    remaining.remove(neighbor)
                    points.add(neighbor)
                    queue.append(neighbor)
        result.append(_Component(frozenset(points)))
    return tuple(result)


def _crop(grid: Grid, points: frozenset[Point]) -> Grid:
    if not points:
        raise ValueError("cannot crop empty selection")
    top = min(row for row, _ in points)
    bottom = max(row for row, _ in points)
    left = min(column for _, column in points)
    right = max(column for _, column in points)
    return tuple(tuple(grid[row][left : right + 1]) for row in range(top, bottom + 1))


def _render_selection(
    grid: Grid,
    components: tuple[_Component, ...],
    selected_indexes: frozenset[int],
    action: str,
    target_color: int | None,
) -> Grid:
    if not selected_indexes:
        raise ValueError("selector matched no components")
    selected = frozenset(point for index in selected_indexes for point in components[index].points)
    background = _background(grid)
    if action == "extract":
        return _crop(grid, selected)
    result = [list(row) for row in grid]
    if action == "delete":
        for row, column in selected:
            result[row][column] = background
    elif action == "retain":
        for row, values in enumerate(result):
            for column, cell in enumerate(values):
                if cell != background and (row, column) not in selected:
                    result[row][column] = background
    elif action == "recolor_selected":
        if type(target_color) is not int:
            raise ValueError("recolor action requires one exact color")
        for row, column in selected:
            result[row][column] = target_color
    elif action == "recolor_all_to_selected":
        colors = {grid[row][column] for row, column in selected}
        if len(colors) != 1:
            raise ValueError("selected component does not have one exact color")
        color = next(iter(colors))
        for row, values in enumerate(result):
            for column, cell in enumerate(values):
                if cell != background:
                    result[row][column] = color
    else:
        raise ValueError("unknown selection action")
    output = tuple(tuple(row) for row in result)
    if output == grid:
        raise ValueError("program made no change")
    return output


@dataclass(frozen=True, slots=True)
class RelativeOrderProgram:
    component_mode: str
    selector: str
    action: str
    target_color: int | None = None

    @property
    def structural_key(self) -> str:
        return (
            "high_leverage:relative_order:rows:"
            f"{self.component_mode}:{self.selector}:{self.action}:{self.target_color}"
        )

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        components = _components(grid, self.component_mode)
        if len(components) < 2:
            raise ValueError("strict rank requires at least two components")
        intervals = [(component.bounds[0], component.bounds[1]) for component in components]
        if self.selector == "top":
            selected = [
                index
                for index, interval in enumerate(intervals)
                if all(
                    index == other or interval[1] <= candidate[0]
                    for other, candidate in enumerate(intervals)
                )
            ]
        elif self.selector == "bottom":
            selected = [
                index
                for index, interval in enumerate(intervals)
                if all(
                    index == other or candidate[1] <= interval[0]
                    for other, candidate in enumerate(intervals)
                )
            ]
        else:
            raise ValueError("unknown strict rank selector")
        if len(selected) != 1:
            raise ValueError("strict rank is incomparable or not unique")
        return _render_selection(
            grid,
            components,
            frozenset(selected),
            self.action,
            self.target_color,
        )


@dataclass(frozen=True, slots=True)
class ShapeEquivalenceProgram:
    component_mode: str
    transforms: frozenset[ShapeTransform]
    selector: str
    action: str

    @property
    def structural_key(self) -> str:
        transforms = ",".join(sorted(transform.value for transform in self.transforms))
        return (
            "high_leverage:shape_equivalence:"
            f"{self.component_mode}:{transforms}:{self.selector}:{self.action}"
        )

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        components = _components(grid, self.component_mode)
        if len(components) < 2:
            raise ValueError("shape partition requires at least two components")
        classes: dict[tuple[Point, ...], list[int]] = {}
        for index, component in enumerate(components):
            signature = canonical_shape_signature(component.points, self.transforms)
            classes.setdefault(signature, []).append(index)
        wanted = 1 if self.selector == "singleton" else 2
        selected = frozenset(
            index
            for indexes in classes.values()
            if (len(indexes) == wanted if wanted == 1 else len(indexes) >= wanted)
            for index in indexes
        )
        return _render_selection(grid, components, selected, self.action, None)


def _exterior_background(grid: Grid) -> frozenset[Point]:
    background = _background(grid)
    candidates = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == background
    }
    exterior: set[Point] = set()
    queue = deque(
        point
        for point in candidates
        if point[0] in {0, len(grid) - 1} or point[1] in {0, len(grid[0]) - 1}
    )
    exterior.update(queue)
    while queue:
        row, column = queue.popleft()
        for neighbor in (
            (row - 1, column),
            (row + 1, column),
            (row, column - 1),
            (row, column + 1),
        ):
            if neighbor in candidates and neighbor not in exterior:
                exterior.add(neighbor)
                queue.append(neighbor)
    return frozenset(exterior)


def _measure(grid: Grid, name: str) -> int:
    background = _background(grid)
    foreground = _components(grid, "foreground")
    monochrome = _components(grid, "monochrome")
    foreground_points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    }
    if name == "foreground_components":
        return len(foreground)
    if name == "monochrome_components":
        return len(monochrome)
    if name == "foreground_cells":
        return len(foreground_points)
    if name == "distinct_foreground_colors":
        return len({grid[row][column] for row, column in foreground_points})
    if name == "enclosed_background_cells":
        background_points = {
            (row, column)
            for row, values in enumerate(grid)
            for column, cell in enumerate(values)
            if cell == background
        }
        return len(background_points - set(_exterior_background(grid)))
    if name == "hole_regions":
        holes = {
            (row, column)
            for row, values in enumerate(grid)
            for column, cell in enumerate(values)
            if cell == background
        } - set(_exterior_background(grid))
        count = 0
        while holes:
            count += 1
            seed = min(holes)
            holes.remove(seed)
            queue = deque((seed,))
            while queue:
                row, column = queue.popleft()
                for neighbor in (
                    (row - 1, column),
                    (row + 1, column),
                    (row, column - 1),
                    (row, column + 1),
                ):
                    if neighbor in holes:
                        holes.remove(neighbor)
                        queue.append(neighbor)
        return count
    if name == "border_touching_components":
        return sum(
            any(
                row in {0, len(grid) - 1} or column in {0, len(grid[0]) - 1}
                for row, column in component.points
            )
            for component in foreground
        )
    if name in {"solid_components", "non_solid_components"}:
        solid = sum(
            len(component.points)
            == (component.bounds[1] - component.bounds[0])
            * (component.bounds[3] - component.bounds[2])
            for component in foreground
        )
        return solid if name == "solid_components" else len(foreground) - solid
    if name in {"largest_component_area", "smallest_component_area"}:
        if not foreground:
            raise ValueError("component-area measure requires foreground")
        areas = [len(component.points) for component in foreground]
        return max(areas) if name == "largest_component_area" else min(areas)
    raise ValueError("unknown bounded measure")


@dataclass(frozen=True, slots=True)
class UnaryTallyProgram:
    measure: str
    orientation: str
    foreground: int
    background: int
    zero_policy: str

    @property
    def structural_key(self) -> str:
        return (
            "high_leverage:unary_tally:"
            f"{self.measure}:{self.orientation}:{self.foreground}:{self.background}:"
            f"{self.zero_policy}"
        )

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        measure = _measure(grid, self.measure)
        if measure == 0:
            if self.zero_policy == "reject":
                raise ValueError("zero measure rejected by explicit policy")
            return ((self.background,),)
        if self.orientation == "rows":
            return (tuple(self.foreground for _ in range(measure)),)
        if self.orientation == "columns":
            return tuple((self.foreground,) for _ in range(measure))
        raise ValueError("unknown tally orientation")


_TRANSFORM_GROUPS = (
    frozenset({ShapeTransform.IDENTITY}),
    frozenset(
        {
            ShapeTransform.IDENTITY,
            ShapeTransform.ROTATE_90,
            ShapeTransform.ROTATE_180,
            ShapeTransform.ROTATE_270,
        }
    ),
    frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_ROWS}),
    frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_COLUMNS}),
    frozenset(ShapeTransform),
)

_MEASURES = (
    "border_touching_components",
    "distinct_foreground_colors",
    "enclosed_background_cells",
    "foreground_cells",
    "foreground_components",
    "hole_regions",
    "largest_component_area",
    "monochrome_components",
    "non_solid_components",
    "smallest_component_area",
    "solid_components",
)


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[RelativeOrderProgram | ShapeEquivalenceProgram | UnaryTallyProgram, ...]:
    """Return only finite programs reproducing every training output exactly."""

    if not training_pairs:
        return ()
    colors = sorted(
        {
            cell
            for source, target in training_pairs
            for grid in (source, target)
            for row in grid
            for cell in row
        }
    )
    candidates: list[RelativeOrderProgram | ShapeEquivalenceProgram | UnaryTallyProgram] = []
    for mode in ("foreground", "monochrome"):
        for selector in ("top", "bottom"):
            for action in ("delete", "extract", "retain", "recolor_all_to_selected"):
                candidates.append(RelativeOrderProgram(mode, selector, action))
            for color in colors:
                candidates.append(RelativeOrderProgram(mode, selector, "recolor_selected", color))
        for transforms in _TRANSFORM_GROUPS:
            for selector in ("singleton", "repeated"):
                for action in ("delete", "extract", "retain"):
                    candidates.append(ShapeEquivalenceProgram(mode, transforms, selector, action))
    for measure in _MEASURES:
        for orientation in ("rows", "columns"):
            for foreground in colors:
                for background in colors:
                    if foreground != background:
                        for zero_policy in ("reject", "single_background_cell"):
                            candidates.append(
                                UnaryTallyProgram(
                                    measure,
                                    orientation,
                                    foreground,
                                    background,
                                    zero_policy,
                                )
                            )
    exact = []
    seen: set[str] = set()
    for program in candidates:
        if program.structural_key in seen:
            continue
        seen.add(program.structural_key)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                exact.append(program)
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    return tuple(sorted(exact, key=lambda program: program.structural_key))
