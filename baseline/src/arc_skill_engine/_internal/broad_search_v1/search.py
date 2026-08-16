"""Typed, task-agnostic compositions over reusable grid transformations."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from itertools import product
from time import monotonic

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class Source:
    kind: str
    color: int | None = None
    selector: str | None = None

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.color}:{self.selector}"


@dataclass(frozen=True, slots=True)
class BroadProgram:
    source: Source
    geometry: str
    resize: str
    row_factor: int
    column_factor: int
    color_map: tuple[tuple[int, int], ...]

    @property
    def structural_key(self) -> str:
        mapping = ",".join(f"{old}>{new}" for old, new in self.color_map)
        return (
            f"{self.source.key}|{self.geometry}|{self.resize}:"
            f"{self.row_factor}x{self.column_factor}|{mapping}"
        )

    @property
    def description_length(self) -> int:
        return 1 + (self.source.kind != "input") + (self.geometry != "identity") + (
            self.resize != "none"
        ) + len(self.color_map)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        result = _extract(_grid(value), self.source)
        result = _geometry(result, self.geometry)
        result = _resize(result, self.resize, self.row_factor, self.column_factor)
        mapping = dict(self.color_map)
        return tuple(tuple(mapping.get(cell, cell) for cell in row) for row in result)


@dataclass(frozen=True, slots=True)
class RuleProgram:
    feature_kind: str
    mapping: tuple[tuple[tuple[object, ...], int], ...]

    @property
    def structural_key(self) -> str:
        return f"rule:{self.feature_kind}:{self.mapping}"

    @property
    def description_length(self) -> int:
        complexity = {
            "component_count": 2,
            "component_size": 2,
            "component": 2,
            "neighbors": 3,
            "cross": 4,
            "symmetry": 4,
            "row_column": 4,
            "rays": 5,
        }[self.feature_kind]
        return complexity + len(self.mapping)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        features = _feature_grid(grid, self.feature_kind)
        mapping = dict(self.mapping)
        return tuple(
            tuple(mapping.get(features[row][column], grid[row][column]) for column in range(len(grid[0])))
            for row in range(len(grid))
        )


@dataclass(frozen=True, slots=True)
class PanelProgram:
    split: str
    row_count: int
    column_count: int
    geometry: str
    operation: str
    background: int
    color_map: tuple[tuple[int, int], ...]

    @property
    def structural_key(self) -> str:
        return (
            f"panels:{self.split}:{self.row_count}x{self.column_count}:"
            f"{self.geometry}:{self.operation}:{self.background}:{self.color_map}"
        )

    @property
    def description_length(self) -> int:
        return 4 + (self.geometry != "identity") + len(self.color_map)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        panels = _split_panels(grid, self.split, self.row_count, self.column_count)
        panels = tuple(_geometry(panel, self.geometry) for panel in panels)
        combined = _combine_panels(panels, self.operation, self.background)
        mapping = dict(self.color_map)
        return tuple(tuple(mapping.get(cell, cell) for cell in row) for row in combined)


@dataclass(frozen=True, slots=True)
class ComponentProgram:
    source_color: int
    selector: str
    action: str
    output_color: int

    @property
    def structural_key(self) -> str:
        return f"components:{self.source_color}:{self.selector}:{self.action}:{self.output_color}"

    @property
    def description_length(self) -> int:
        return 4

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        components = _components(grid, self.source_color)
        selected = _select_components(components, self.selector)
        result = [list(row) for row in grid]
        for component in selected:
            rows = [row for row, _ in component]
            columns = [column for _, column in component]
            top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
            if self.action == "recolor":
                points = set(component)
            elif self.action == "fill_bbox":
                points = {
                    (row, column)
                    for row in range(top, bottom + 1)
                    for column in range(left, right + 1)
                }
            elif self.action == "outline_bbox":
                points = {
                    (row, column)
                    for row in range(top, bottom + 1)
                    for column in range(left, right + 1)
                    if row in {top, bottom} or column in {left, right}
                }
            elif self.action == "complete_bbox":
                points = {
                    (row, column)
                    for row in range(top, bottom + 1)
                    for column in range(left, right + 1)
                    if (row, column) not in component
                }
            elif self.action == "complete_rotational":
                points = set(component) | {
                    (top + bottom - row, left + right - column) for row, column in component
                }
            else:
                raise ValueError("unknown component action")
            for row, column in points:
                result[row][column] = self.output_color
        return tuple(tuple(row) for row in result)


@dataclass(frozen=True, slots=True)
class CanvasProgram:
    strategy: str
    source_color: int
    output_color: int
    background: int

    @property
    def structural_key(self) -> str:
        return f"canvas:{self.strategy}:{self.source_color}:{self.output_color}:{self.background}"

    @property
    def description_length(self) -> int:
        return 4

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        result = [list(row) for row in grid]
        points: set[Point] = set()
        if self.strategy in {"connect_rows", "connect_columns", "connect_both"}:
            if self.strategy in {"connect_rows", "connect_both"}:
                for row in range(len(grid)):
                    columns = [column for column, cell in enumerate(grid[row]) if cell == self.source_color]
                    if len(columns) >= 2:
                        points |= {(row, column) for column in range(min(columns), max(columns) + 1)}
            if self.strategy in {"connect_columns", "connect_both"}:
                for column in range(len(grid[0])):
                    rows = [row for row in range(len(grid)) if grid[row][column] == self.source_color]
                    if len(rows) >= 2:
                        points |= {(row, column) for row in range(min(rows), max(rows) + 1)}
        elif self.strategy == "fill_enclosed":
            candidates = {
                (row, column)
                for row in range(len(grid))
                for column in range(len(grid[0]))
                if grid[row][column] == self.background
            }
            exterior = {
                point
                for point in candidates
                if point[0] in {0, len(grid) - 1} or point[1] in {0, len(grid[0]) - 1}
            }
            queue = deque(exterior)
            while queue:
                row, column = queue.popleft()
                for neighbor in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                    if neighbor in candidates and neighbor not in exterior:
                        exterior.add(neighbor)
                        queue.append(neighbor)
            points = candidates - exterior
        elif self.strategy in {"symmetry_horizontal", "symmetry_vertical", "symmetry_rotational"}:
            source = {
                (row, column)
                for row in range(len(grid))
                for column in range(len(grid[0]))
                if grid[row][column] == self.source_color
            }
            if self.strategy == "symmetry_horizontal":
                points = {(row, len(grid[0]) - 1 - column) for row, column in source}
            elif self.strategy == "symmetry_vertical":
                points = {(len(grid) - 1 - row, column) for row, column in source}
            else:
                points = {
                    (len(grid) - 1 - row, len(grid[0]) - 1 - column) for row, column in source
                }
        elif self.strategy.startswith("gravity_"):
            axis = self.strategy.removeprefix("gravity_")
            result = [list(row) for row in grid]
            if axis in {"left", "right"}:
                for row in range(len(grid)):
                    objects = [cell for cell in grid[row] if cell != self.background]
                    packed = (
                        objects + [self.background] * (len(grid[0]) - len(objects))
                        if axis == "left"
                        else [self.background] * (len(grid[0]) - len(objects)) + objects
                    )
                    result[row] = packed
            else:
                for column in range(len(grid[0])):
                    objects = [grid[row][column] for row in range(len(grid)) if grid[row][column] != self.background]
                    packed = (
                        objects + [self.background] * (len(grid) - len(objects))
                        if axis == "up"
                        else [self.background] * (len(grid) - len(objects)) + objects
                    )
                    for row, cell in enumerate(packed):
                        result[row][column] = cell
            candidate = tuple(tuple(row) for row in result)
            if candidate == grid:
                raise ValueError("gravity made no change")
            return candidate
        elif self.strategy.startswith("ray_"):
            direction = {
                "ray_up": (-1, 0),
                "ray_down": (1, 0),
                "ray_left": (0, -1),
                "ray_right": (0, 1),
            }[self.strategy]
            markers = [
                (row, column)
                for row in range(len(grid))
                for column in range(len(grid[0]))
                if grid[row][column] == self.source_color
            ]
            for row, column in markers:
                row += direction[0]
                column += direction[1]
                while 0 <= row < len(grid) and 0 <= column < len(grid[0]):
                    if grid[row][column] != self.background:
                        break
                    points.add((row, column))
                    row += direction[0]
                    column += direction[1]
        else:
            raise ValueError("unknown canvas strategy")
        if not points:
            raise ValueError("canvas strategy made no selection")
        for row, column in points:
            if grid[row][column] == self.background:
                result[row][column] = self.output_color
        return tuple(tuple(row) for row in result)


@dataclass(frozen=True, slots=True)
class BroadOutcome:
    program: BroadProgram | RuleProgram | PanelProgram | ComponentProgram | CanvasProgram | None
    generated: int
    executed: int
    elapsed_seconds: float


def _components(grid: Grid, color: int) -> tuple[frozenset[Point], ...]:
    remaining = {
        (row, column)
        for row in range(len(grid))
        for column in range(len(grid[0]))
        if grid[row][column] == color
    }
    result = []
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        component = {seed}
        queue = deque([seed])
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
                    component.add(neighbor)
                    queue.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _crop(grid: Grid, points: set[Point]) -> Grid:
    if not points:
        raise ValueError("empty crop")
    top = min(row for row, _ in points)
    bottom = max(row for row, _ in points)
    left = min(column for _, column in points)
    right = max(column for _, column in points)
    return tuple(tuple(grid[row][left : right + 1]) for row in range(top, bottom + 1))


def _panels(grid: Grid) -> tuple[Grid, ...]:
    full_rows = tuple(row for row, values in enumerate(grid) if len(set(values)) == 1)
    full_columns = tuple(
        column
        for column in range(len(grid[0]))
        if len({grid[row][column] for row in range(len(grid))}) == 1
    )

    def spans(length: int, separators: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
        bounds = (-1, *separators, length)
        return tuple((left + 1, right) for left, right in zip(bounds, bounds[1:]) if left + 1 < right)

    row_spans = spans(len(grid), full_rows)
    column_spans = spans(len(grid[0]), full_columns)
    if len(row_spans) * len(column_spans) <= 1:
        raise ValueError("no separator panels")
    return tuple(
        tuple(tuple(grid[row][left:right]) for row in range(top, bottom))
        for top, bottom in row_spans
        for left, right in column_spans
    )


def _separator_spans(grid: Grid) -> tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]:
    def spans(length: int, separators: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
        bounds = (-1, *separators, length)
        return tuple((left + 1, right) for left, right in zip(bounds, bounds[1:]) if left + 1 < right)

    def choose(length: int, candidates: dict[int, list[int]]) -> tuple[tuple[int, int], ...]:
        options = [(0, ((0, length),))]
        for lines in candidates.values():
            result = spans(length, tuple(lines))
            extents = {right - left for left, right in result}
            if len(result) > 1 and len(extents) == 1:
                options.append((len(lines), result))
        return max(options, key=lambda item: item[0])[1]

    row_candidates: dict[int, list[int]] = {}
    for row, values in enumerate(grid):
        if len(set(values)) == 1:
            row_candidates.setdefault(values[0], []).append(row)
    column_candidates: dict[int, list[int]] = {}
    for column in range(len(grid[0])):
        values = {grid[row][column] for row in range(len(grid))}
        if len(values) == 1:
            column_candidates.setdefault(next(iter(values)), []).append(column)
    return choose(len(grid), row_candidates), choose(len(grid[0]), column_candidates)


def _split_panels(grid: Grid, split: str, row_count: int, column_count: int) -> tuple[Grid, ...]:
    if split == "separators":
        row_spans, column_spans = _separator_spans(grid)
        if (len(row_spans), len(column_spans)) != (row_count, column_count):
            raise ValueError("separator layout changed")
    elif split == "equal":
        if len(grid) % row_count or len(grid[0]) % column_count:
            raise ValueError("grid is not evenly divisible")
        panel_height = len(grid) // row_count
        panel_width = len(grid[0]) // column_count
        row_spans = tuple((index * panel_height, (index + 1) * panel_height) for index in range(row_count))
        column_spans = tuple((index * panel_width, (index + 1) * panel_width) for index in range(column_count))
    else:
        raise ValueError("unknown split")
    panels = tuple(
        tuple(tuple(grid[row][left:right]) for row in range(top, bottom))
        for top, bottom in row_spans
        for left, right in column_spans
    )
    if len({(len(panel), len(panel[0])) for panel in panels}) != 1:
        raise ValueError("panels do not share a shape")
    return panels


def _combine_panels(panels: tuple[Grid, ...], operation: str, background: int) -> Grid:
    height, width = len(panels[0]), len(panels[0][0])
    result = []
    for row in range(height):
        values = []
        for column in range(width):
            cells = tuple(panel[row][column] for panel in panels)
            foreground = tuple(cell for cell in cells if cell != background)
            if operation == "first_foreground":
                value = foreground[0] if foreground else background
            elif operation == "last_foreground":
                value = foreground[-1] if foreground else background
            elif operation == "foreground_count":
                value = len(foreground)
            elif operation == "distinct_count":
                value = len(set(foreground))
            elif operation == "xor":
                value = int(len(foreground) == 1)
            elif operation == "intersection":
                value = int(len(foreground) == len(panels))
            elif operation == "union":
                value = int(bool(foreground))
            elif operation == "agreement":
                value = cells[0] if len(set(cells)) == 1 else background
            else:
                raise ValueError("unknown panel operation")
            values.append(value)
        result.append(tuple(values))
    return tuple(result)


def _select(items: tuple[Grid, ...] | tuple[frozenset[Point], ...], selector: str):
    if not items:
        raise ValueError("no selectable items")
    if selector == "first":
        return items[0]
    if selector == "last":
        return items[-1]
    if selector == "largest":
        return max(items, key=lambda item: (len(item), item))
    if selector == "smallest":
        return min(items, key=lambda item: (len(item), item))
    if selector == "unique_largest":
        ranked = sorted(items, key=len, reverse=True)
        if len(ranked) > 1 and len(ranked[0]) == len(ranked[1]):
            raise ValueError("largest item is not unique")
        return ranked[0]
    if selector == "unique_smallest":
        ranked = sorted(items, key=len)
        if len(ranked) > 1 and len(ranked[0]) == len(ranked[1]):
            raise ValueError("smallest item is not unique")
        return ranked[0]
    raise ValueError("unknown selector")


def _select_components(
    components: tuple[frozenset[Point], ...], selector: str
) -> tuple[frozenset[Point], ...]:
    if not components:
        raise ValueError("no selectable components")
    if selector == "all":
        return components
    if selector == "singletons":
        selected = tuple(component for component in components if len(component) == 1)
    elif selector == "non_singletons":
        selected = tuple(component for component in components if len(component) > 1)
    elif selector in {"largest", "smallest", "unique_largest", "unique_smallest"}:
        selected = (_select(components, selector),)
    elif selector == "solid_rectangles":
        selected = tuple(
            component
            for component in components
            if len(component)
            == (max(row for row, _ in component) - min(row for row, _ in component) + 1)
            * (max(column for _, column in component) - min(column for _, column in component) + 1)
        )
    elif selector == "non_rectangles":
        selected = tuple(
            component
            for component in components
            if len(component)
            != (max(row for row, _ in component) - min(row for row, _ in component) + 1)
            * (max(column for _, column in component) - min(column for _, column in component) + 1)
        )
    else:
        raise ValueError("unknown component selector")
    if not selected:
        raise ValueError("selector matched no components")
    return selected


def _extract(grid: Grid, source: Source) -> Grid:
    if source.kind == "input":
        return grid
    if source.kind == "non_color_bbox":
        points = {
            (row, column)
            for row in range(len(grid))
            for column in range(len(grid[0]))
            if grid[row][column] != source.color
        }
        return _crop(grid, points)
    if source.kind == "color_bbox":
        points = {
            (row, column)
            for row in range(len(grid))
            for column in range(len(grid[0]))
            if grid[row][column] == source.color
        }
        return _crop(grid, points)
    if source.kind == "component_bbox":
        if source.color is None or source.selector is None:
            raise ValueError("component source lacks parameters")
        component = _select(_components(grid, source.color), source.selector)
        return _crop(grid, set(component))
    if source.kind == "component_mask":
        if source.color is None or source.selector is None:
            raise ValueError("component mask source lacks parameters")
        component = _select(_components(grid, source.color), source.selector)
        rows = [row for row, _ in component]
        columns = [column for _, column in component]
        background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
        return tuple(
            tuple(
                source.color if (row, column) in component else background
                for column in range(min(columns), max(columns) + 1)
            )
            for row in range(min(rows), max(rows) + 1)
        )
    if source.kind == "panel":
        if source.selector is None:
            raise ValueError("panel source lacks selector")
        return _select(_panels(grid), source.selector)
    raise ValueError("unknown source")


def _geometry(grid: Grid, operation: str) -> Grid:
    if operation == "identity":
        return grid
    if operation == "rotate90":
        return tuple(tuple(grid[len(grid) - 1 - row][column] for row in range(len(grid))) for column in range(len(grid[0])))
    if operation == "rotate180":
        return tuple(tuple(reversed(row)) for row in reversed(grid))
    if operation == "rotate270":
        return tuple(tuple(grid[row][len(grid[0]) - 1 - column] for row in range(len(grid))) for column in range(len(grid[0])))
    if operation == "reflect_rows":
        return tuple(reversed(grid))
    if operation == "reflect_columns":
        return tuple(tuple(reversed(row)) for row in grid)
    if operation == "transpose":
        return tuple(tuple(grid[row][column] for row in range(len(grid))) for column in range(len(grid[0])))
    if operation == "anti_transpose":
        return tuple(tuple(grid[len(grid) - 1 - row][len(grid[0]) - 1 - column] for row in range(len(grid))) for column in range(len(grid[0])))
    raise ValueError("unknown geometry")


def _resize(grid: Grid, operation: str, row_factor: int, column_factor: int) -> Grid:
    if operation == "none":
        return grid
    if operation == "scale":
        return tuple(
            tuple(cell for cell in row for _ in range(column_factor))
            for row in grid
            for _ in range(row_factor)
        )
    if operation == "tile":
        return tuple(
            tuple(grid[row % len(grid)][column % len(grid[0])] for column in range(len(grid[0]) * column_factor))
            for row in range(len(grid) * row_factor)
        )
    if operation == "concat_h_reflect":
        return tuple(tuple((*row, *reversed(row))) for row in grid)
    if operation == "concat_h_reflect_first":
        return tuple(tuple((*reversed(row), *row)) for row in grid)
    if operation == "concat_v_reflect":
        return tuple((*grid, *reversed(grid)))
    if operation == "concat_v_reflect_first":
        return tuple((*reversed(grid), *grid))
    if operation == "concat_h_repeat":
        return tuple(tuple((*row, *row)) for row in grid)
    if operation == "concat_v_repeat":
        return tuple((*grid, *grid))
    raise ValueError("unknown resize")


def _sources(inputs: tuple[Grid, ...]) -> tuple[Source, ...]:
    shared_colors = set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs))
    sources = [Source("input")]
    for color in sorted(shared_colors):
        sources.extend((Source("non_color_bbox", color), Source("color_bbox", color)))
        for selector in ("first", "last", "largest", "smallest", "unique_largest", "unique_smallest"):
            sources.append(Source("component_bbox", color, selector))
            sources.append(Source("component_mask", color, selector))
    for selector in ("first", "last", "largest", "smallest", "unique_largest", "unique_smallest"):
        sources.append(Source("panel", selector=selector))
    return tuple(sources)


def _infer_mapping(values: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[tuple[int, int], ...] | None:
    mapping: dict[int, int] = {}
    for value, target in zip(values, targets):
        if (len(value), len(value[0])) != (len(target), len(target[0])):
            return None
        for row, target_row in zip(value, target):
            for source_cell, target_cell in zip(row, target_row):
                previous = mapping.setdefault(source_cell, target_cell)
                if previous != target_cell:
                    return None
    return tuple(sorted((old, new) for old, new in mapping.items() if old != new))


def _component_metadata(grid: Grid) -> dict[Point, tuple[object, ...]]:
    metadata: dict[Point, tuple[object, ...]] = {}
    for color in sorted({cell for row in grid for cell in row}):
        components = _components(grid, color)
        sizes = Counter(len(component) for component in components)
        ordered_sizes = sorted({len(component) for component in components})
        for component in components:
            rows = [row for row, _ in component]
            columns = [column for _, column in component]
            height = max(rows) - min(rows) + 1
            width = max(columns) - min(columns) + 1
            touches = (
                min(rows) == 0,
                max(rows) == len(grid) - 1,
                min(columns) == 0,
                max(columns) == len(grid[0]) - 1,
            )
            value = (
                color,
                len(component),
                height,
                width,
                len(component) == height * width,
                sizes[len(component)] == 1,
                ordered_sizes.index(len(component)),
                touches,
            )
            for point in component:
                metadata[point] = value
    return metadata


def _ray_value(grid: Grid, row: int, column: int, delta_row: int, delta_column: int) -> int:
    center = grid[row][column]
    row += delta_row
    column += delta_column
    while 0 <= row < len(grid) and 0 <= column < len(grid[0]):
        if grid[row][column] != center:
            return grid[row][column]
        row += delta_row
        column += delta_column
    return -1


def _feature_grid(grid: Grid, kind: str) -> tuple[tuple[tuple[object, ...], ...], ...]:
    metadata = _component_metadata(grid)
    result = []
    for row in range(len(grid)):
        values = []
        for column in range(len(grid[0])):
            center = grid[row][column]
            if kind == "component_count":
                feature = metadata[(row, column)][:2]
            elif kind == "component_size":
                feature = metadata[(row, column)][:5]
            elif kind == "component":
                feature = metadata[(row, column)]
            elif kind == "neighbors":
                neighbors = Counter(
                    grid[candidate_row][candidate_column]
                    for candidate_row in range(max(0, row - 1), min(len(grid), row + 2))
                    for candidate_column in range(max(0, column - 1), min(len(grid[0]), column + 2))
                    if (candidate_row, candidate_column) != (row, column)
                )
                feature = (center, tuple(sorted(neighbors.items())))
            elif kind == "cross":
                feature = (
                    center,
                    grid[row - 1][column] if row else -1,
                    grid[row + 1][column] if row + 1 < len(grid) else -1,
                    grid[row][column - 1] if column else -1,
                    grid[row][column + 1] if column + 1 < len(grid[0]) else -1,
                )
            elif kind == "symmetry":
                feature = (
                    center,
                    grid[row][len(grid[0]) - 1 - column],
                    grid[len(grid) - 1 - row][column],
                    grid[len(grid) - 1 - row][len(grid[0]) - 1 - column],
                )
            elif kind == "row_column":
                feature = (
                    center,
                    tuple(sorted(Counter(grid[row]).items())),
                    tuple(sorted(Counter(grid[index][column] for index in range(len(grid))).items())),
                )
            elif kind == "rays":
                feature = (
                    center,
                    _ray_value(grid, row, column, -1, 0),
                    _ray_value(grid, row, column, 1, 0),
                    _ray_value(grid, row, column, 0, -1),
                    _ray_value(grid, row, column, 0, 1),
                )
            else:
                raise ValueError("unknown feature kind")
            values.append(feature)
        result.append(tuple(values))
    return tuple(result)


def _rule_programs(inputs: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[RuleProgram, ...]:
    if len(inputs) < 2 or any(
        (len(source), len(source[0])) != (len(target), len(target[0]))
        for source, target in zip(inputs, targets)
    ):
        return ()
    programs = []
    for kind in (
        "component_count",
        "component_size",
        "component",
        # Immediate-neighbor signatures overfit sparse interior edits: unseen
        # repetitions of a locally identical feature can change multiplicity.
        # Keep the feature implementation for decoding historical programs,
        # but do not synthesize new programs from it.
        "cross",
        "symmetry",
        "row_column",
        "rays",
    ):
        mapping: dict[tuple[object, ...], int] = {}
        valid = True
        for source, target in zip(inputs, targets):
            features = _feature_grid(source, kind)
            for row in range(len(source)):
                for column in range(len(source[0])):
                    feature = features[row][column]
                    output = target[row][column]
                    prior = mapping.setdefault(feature, output)
                    if prior != output:
                        valid = False
                        break
                if not valid:
                    break
            if not valid:
                break
        if not valid:
            continue
        changed = tuple(
            sorted(
                (feature, output)
                for feature, output in mapping.items()
                if any(
                    feature == features[row][column] and source[row][column] != output
                    for source in inputs
                    for features in (_feature_grid(source, kind),)
                    for row in range(len(source))
                    for column in range(len(source[0]))
                )
            )
        )
        program = RuleProgram(kind, changed)
        if not all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
            continue
        # Reject feature dictionaries that only memorize one training example.
        # Every changed feature must have independent support in at least two pairs.
        supported = True
        for feature, _ in changed:
            pair_support = sum(
                any(feature in row for row in _feature_grid(source, kind)) for source in inputs
            )
            if pair_support < 2:
                supported = False
                break
        if supported:
            programs.append(program)
    return tuple(programs)


def _panel_programs(inputs: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[PanelProgram, ...]:
    candidates = []
    layouts: set[tuple[str, int, int]] = set()
    for row_count, column_count in ((1, 2), (1, 3), (1, 4), (2, 1), (3, 1), (4, 1), (2, 2), (3, 3)):
        layouts.add(("equal", row_count, column_count))
    try:
        separator_layouts = tuple(_separator_spans(grid) for grid in inputs)
        counts = {(len(rows), len(columns)) for rows, columns in separator_layouts}
        if len(counts) == 1:
            row_count, column_count = next(iter(counts))
            if row_count * column_count > 1:
                layouts.add(("separators", row_count, column_count))
    except (TypeError, ValueError):
        pass
    backgrounds = sorted(set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs)))
    geometries = (
        "identity",
        "rotate90",
        "rotate180",
        "rotate270",
        "reflect_rows",
        "reflect_columns",
        "transpose",
        "anti_transpose",
    )
    operations = (
        "first_foreground",
        "last_foreground",
        "foreground_count",
        "distinct_count",
        "xor",
        "intersection",
        "union",
        "agreement",
    )
    for split, row_count, column_count in sorted(layouts):
        for geometry, operation, background in product(geometries, operations, backgrounds):
            try:
                values = tuple(
                    _combine_panels(
                        tuple(
                            _geometry(panel, geometry)
                            for panel in _split_panels(grid, split, row_count, column_count)
                        ),
                        operation,
                        background,
                    )
                    for grid in inputs
                )
            except (TypeError, ValueError):
                continue
            mapping = _infer_mapping(values, targets)
            if mapping is None:
                continue
            program = PanelProgram(
                split, row_count, column_count, geometry, operation, background, mapping
            )
            if all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
                candidates.append(program)
    return tuple(candidates)


def _component_programs(
    inputs: tuple[Grid, ...], targets: tuple[Grid, ...]
) -> tuple[ComponentProgram, ...]:
    if any(
        (len(source), len(source[0])) != (len(target), len(target[0]))
        for source, target in zip(inputs, targets)
    ):
        return ()
    colors = sorted(
        set.intersection(*(set(cell for row in grid for cell in row) for grid in (*inputs, *targets)))
    )
    output_colors = sorted(set(cell for grid in targets for row in grid for cell in row))
    selectors = (
        "all",
        "singletons",
        "non_singletons",
        "largest",
        "smallest",
        "unique_largest",
        "unique_smallest",
        "solid_rectangles",
        "non_rectangles",
    )
    actions = ("recolor", "fill_bbox", "outline_bbox", "complete_bbox", "complete_rotational")
    candidates = []
    for source_color, selector, action, output_color in product(
        colors, selectors, actions, output_colors
    ):
        if source_color == output_color and action == "recolor":
            continue
        program = ComponentProgram(source_color, selector, action, output_color)
        try:
            if all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
                candidates.append(program)
        except (TypeError, ValueError):
            continue
    return tuple(candidates)


def _canvas_programs(inputs: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[CanvasProgram, ...]:
    if any(
        (len(source), len(source[0])) != (len(target), len(target[0]))
        for source, target in zip(inputs, targets)
    ):
        return ()
    input_colors = sorted(set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs)))
    target_colors = sorted(set(cell for grid in targets for row in grid for cell in row))
    strategies = (
        "connect_rows",
        "connect_columns",
        "connect_both",
        "fill_enclosed",
        "symmetry_horizontal",
        "symmetry_vertical",
        "symmetry_rotational",
        "gravity_up",
        "gravity_down",
        "gravity_left",
        "gravity_right",
        "ray_up",
        "ray_down",
        "ray_left",
        "ray_right",
    )
    candidates = []
    for strategy, source_color, output_color, background in product(
        strategies, input_colors, target_colors, input_colors
    ):
        program = CanvasProgram(strategy, source_color, output_color, background)
        try:
            if all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
                candidates.append(program)
        except (TypeError, ValueError):
            continue
    return tuple(candidates)


def search(
    *,
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    max_generated: int = 100_000,
    max_seconds: float = 30.0,
) -> BroadOutcome:
    started = monotonic()
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    geometries = (
        "identity",
        "rotate90",
        "rotate180",
        "rotate270",
        "reflect_rows",
        "reflect_columns",
        "transpose",
        "anti_transpose",
    )
    generated = 0
    executed = 0
    seen: set[tuple[Grid, ...]] = set()
    exact: list[BroadProgram] = []
    rule_programs = _rule_programs(inputs, targets)
    generated += len(rule_programs)
    executed += len(rule_programs)
    panel_programs = _panel_programs(inputs, targets)
    generated += len(panel_programs)
    executed += len(panel_programs)
    component_programs = _component_programs(inputs, targets)
    generated += len(component_programs)
    executed += len(component_programs)
    canvas_programs = _canvas_programs(inputs, targets)
    generated += len(canvas_programs)
    executed += len(canvas_programs)
    for source, geometry in product(_sources(inputs), geometries):
        if generated >= max_generated or monotonic() - started > max_seconds:
            break
        generated += 1
        try:
            transformed = tuple(_geometry(_extract(grid, source), geometry) for grid in inputs)
        except (TypeError, ValueError):
            continue
        resize_specs = [("none", 1, 1)]
        factors = []
        for value, target in zip(transformed, targets):
            if len(target) % len(value) or len(target[0]) % len(value[0]):
                factors = []
                break
            factors.append((len(target) // len(value), len(target[0]) // len(value[0])))
        if factors and len(set(factors)) == 1 and factors[0] != (1, 1):
            row_factor, column_factor = factors[0]
            resize_specs.append(("scale", row_factor, column_factor))
            resize_specs.append(("tile", row_factor, column_factor))
            if (row_factor, column_factor) == (1, 2):
                resize_specs.extend(
                    (
                        ("concat_h_reflect", 1, 2),
                        ("concat_h_reflect_first", 1, 2),
                        ("concat_h_repeat", 1, 2),
                    )
                )
            if (row_factor, column_factor) == (2, 1):
                resize_specs.extend(
                    (
                        ("concat_v_reflect", 2, 1),
                        ("concat_v_reflect_first", 2, 1),
                        ("concat_v_repeat", 2, 1),
                    )
                )
        for resize, row_factor, column_factor in resize_specs:
            if generated >= max_generated or monotonic() - started > max_seconds:
                break
            generated += 1
            try:
                values = tuple(_resize(value, resize, row_factor, column_factor) for value in transformed)
            except (TypeError, ValueError):
                continue
            if values in seen:
                continue
            seen.add(values)
            executed += 1
            mapping = _infer_mapping(values, targets)
            if mapping is None:
                continue
            program = BroadProgram(source, geometry, resize, row_factor, column_factor, mapping)
            if all(program.evaluate(source_grid) == target for source_grid, target in zip(inputs, targets)):
                exact.append(program)
    candidates = [
        *exact,
        *rule_programs,
        *panel_programs,
        *component_programs,
        *canvas_programs,
    ]
    selected = min(candidates, key=lambda program: (program.description_length, program.structural_key)) if candidates else None
    return BroadOutcome(selected, generated, executed, monotonic() - started)
