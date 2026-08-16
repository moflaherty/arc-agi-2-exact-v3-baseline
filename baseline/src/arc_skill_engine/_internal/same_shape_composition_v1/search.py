"""Bounded compositions of governed geometric and set-like grid operations."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import product


Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _transform(grid: Grid, name: str) -> Grid:
    if name == "identity":
        return grid
    if name == "reflect_rows":
        return tuple(reversed(grid))
    if name == "reflect_columns":
        return tuple(tuple(reversed(row)) for row in grid)
    if name == "rotate180":
        return tuple(tuple(reversed(row)) for row in reversed(grid))
    if name == "transpose":
        if len(grid) != len(grid[0]):
            raise ValueError("transpose requires a square grid")
        return tuple(tuple(grid[row][column] for row in range(len(grid))) for column in range(len(grid[0])))
    if name == "anti_transpose":
        return _transform(_transform(_transform(grid, "transpose"), "reflect_rows"), "reflect_columns")
    if name == "rotate90":
        return _transform(_transform(grid, "transpose"), "reflect_columns")
    if name == "rotate270":
        return _transform(_transform(grid, "transpose"), "reflect_rows")
    raise ValueError("unknown transform")


def _background(grid: Grid) -> int:
    return Counter(cell for row in grid for cell in row).most_common(1)[0][0]


def _combine(left: Grid, right: Grid, operation: str, background: int) -> Grid:
    if (len(left), len(left[0])) != (len(right), len(right[0])):
        raise ValueError("composition shape mismatch")
    result = []
    for left_row, right_row in zip(left, right):
        row = []
        for first, second in zip(left_row, right_row):
            first_fg, second_fg = first != background, second != background
            if operation == "union_left":
                value = first if first_fg else second
            elif operation == "union_right":
                value = second if second_fg else first
            elif operation == "intersection_left":
                value = first if first_fg and second_fg else background
            elif operation == "intersection_right":
                value = second if first_fg and second_fg else background
            elif operation == "xor_left":
                value = first if first_fg and not second_fg else second if second_fg and not first_fg else background
            elif operation == "xor_right":
                value = second if second_fg and not first_fg else first if first_fg and not second_fg else background
            elif operation == "agreement":
                value = first if first == second else background
            elif operation == "difference_left":
                value = first if first_fg and not second_fg else background
            elif operation == "difference_right":
                value = second if second_fg and not first_fg else background
            else:
                raise ValueError("unknown operation")
            row.append(value)
        result.append(tuple(row))
    return tuple(result)


def _infer_mapping(values: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[tuple[int, int], ...] | None:
    mapping: dict[int, int] = {}
    for value, target in zip(values, targets):
        if (len(value), len(value[0])) != (len(target), len(target[0])):
            return None
        for source_row, target_row in zip(value, target):
            for source, output in zip(source_row, target_row):
                prior = mapping.setdefault(source, output)
                if prior != output:
                    return None
    return tuple(sorted((source, output) for source, output in mapping.items() if source != output))


@dataclass(frozen=True, slots=True)
class SameShapeProgram:
    left_transform: str
    right_transform: str
    operation: str
    background: int
    color_map: tuple[tuple[int, int], ...]

    @property
    def structural_key(self) -> str:
        mapping = ",".join(f"{source}>{target}" for source, target in self.color_map)
        return f"same_shape:{self.left_transform}:{self.right_transform}:{self.operation}:bg={self.background}:{mapping}"

    @property
    def description_length(self) -> int:
        return 2 + (self.left_transform != "identity") + (self.right_transform != "identity") + len(self.color_map)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        combined = _combine(
            _transform(grid, self.left_transform),
            _transform(grid, self.right_transform),
            self.operation,
            self.background,
        )
        mapping = dict(self.color_map)
        return tuple(tuple(mapping.get(cell, cell) for cell in row) for row in combined)


def search(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[SameShapeProgram, ...]:
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    if any((len(source), len(source[0])) != (len(target), len(target[0])) for source, target in zip(inputs, targets)):
        return ()
    transforms = ("identity", "reflect_rows", "reflect_columns", "rotate180")
    if all(len(grid) == len(grid[0]) for grid in inputs):
        transforms += ("transpose", "anti_transpose", "rotate90", "rotate270")
    operations = (
        "union_left", "union_right", "intersection_left", "intersection_right",
        "xor_left", "xor_right", "agreement", "difference_left", "difference_right",
    )
    backgrounds = sorted(set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs)))
    candidates = []
    seen: set[tuple[Grid, ...]] = set()
    for left, right, operation, background in product(transforms, transforms, operations, backgrounds):
        values = tuple(_combine(_transform(grid, left), _transform(grid, right), operation, background) for grid in inputs)
        if values in seen:
            continue
        seen.add(values)
        mapping = _infer_mapping(values, targets)
        if mapping is None:
            continue
        program = SameShapeProgram(left, right, operation, background, mapping)
        if all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
            candidates.append(program)
    return tuple(sorted(candidates, key=lambda program: (program.description_length, program.structural_key)))


def _roles(grid: Grid) -> tuple[dict[int, int], tuple[int, ...]]:
    counts = Counter(cell for row in grid for cell in row)
    ordered = tuple(color for color, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0])))
    return {color: rank for rank, color in enumerate(ordered)}, ordered


def _components(grid: Grid, color: int) -> tuple[frozenset[tuple[int, int]], ...]:
    remaining = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == color}
    result = []
    while remaining:
        seed = min(remaining)
        component = {seed}
        stack = [seed]
        remaining.remove(seed)
        while stack:
            row, column = stack.pop()
            for neighbor in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    stack.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _cell_features(grid: Grid, kind: str) -> tuple[tuple[tuple[object, ...], ...], ...]:
    roles, _ = _roles(grid)
    component_by_point = {}
    for color in roles:
        components = _components(grid, color)
        size_counts = Counter(len(component) for component in components)
        for component in components:
            rows = [row for row, _ in component]
            columns = [column for _, column in component]
            top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
            metadata = (
                roles[color], len(component), bottom - top + 1, right - left + 1,
                size_counts[len(component)] == 1,
            )
            for row, column in component:
                component_by_point[(row, column)] = (*metadata, row - top, column - left, bottom - row, right - column)
    result = []
    for row in range(len(grid)):
        values = []
        for column in range(len(grid[0])):
            center_role = roles[grid[row][column]]
            if kind == "component_relative":
                feature = component_by_point[(row, column)]
            elif kind == "neighborhood_roles":
                neighborhood = []
                for delta_row in (-1, 0, 1):
                    for delta_column in (-1, 0, 1):
                        candidate_row, candidate_column = row + delta_row, column + delta_column
                        neighborhood.append(
                            roles[grid[candidate_row][candidate_column]]
                            if 0 <= candidate_row < len(grid) and 0 <= candidate_column < len(grid[0])
                            else -1
                        )
                feature = (center_role, *neighborhood)
            elif kind == "row_column_roles":
                row_counts = Counter(roles[cell] for cell in grid[row])
                column_counts = Counter(roles[grid[candidate][column]] for candidate in range(len(grid)))
                feature = (center_role, tuple(sorted(row_counts.items())), tuple(sorted(column_counts.items())))
            else:
                raise ValueError("unknown feature kind")
            values.append(feature)
        result.append(tuple(values))
    return tuple(result)


def _action_values(grid: Grid, row: int, column: int) -> dict[str, int]:
    roles, colors = _roles(grid)
    del roles
    values = {
        "keep": grid[row][column],
        "background": colors[0],
        "rarest": colors[-1],
        "reflect_rows": grid[len(grid) - 1 - row][column],
        "reflect_columns": grid[row][len(grid[0]) - 1 - column],
        "rotate180": grid[len(grid) - 1 - row][len(grid[0]) - 1 - column],
    }
    for name, candidate_row, candidate_column in (
        ("north", row - 1, column), ("south", row + 1, column),
        ("west", row, column - 1), ("east", row, column + 1),
    ):
        if 0 <= candidate_row < len(grid) and 0 <= candidate_column < len(grid[0]):
            values[name] = grid[candidate_row][candidate_column]
    for rank, color in enumerate(colors[:4]):
        values[f"role_{rank}"] = color
    return values


@dataclass(frozen=True, slots=True)
class RelationalCellProgram:
    feature_kind: str
    mapping: tuple[tuple[tuple[object, ...], str], ...]

    @property
    def structural_key(self) -> str:
        return f"same_shape_cell:{self.feature_kind}:{self.mapping}"

    @property
    def description_length(self) -> int:
        return 2 + len(self.mapping)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        features = _cell_features(grid, self.feature_kind)
        mapping = dict(self.mapping)
        result = []
        for row in range(len(grid)):
            values = []
            for column in range(len(grid[0])):
                action = mapping.get(features[row][column], "keep")
                values.append(_action_values(grid, row, column)[action])
            result.append(tuple(values))
        return tuple(result)


def search_cell_rules(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[RelationalCellProgram, ...]:
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    if any((len(source), len(source[0])) != (len(target), len(target[0])) for source, target in zip(inputs, targets)):
        return ()
    priority = ("keep", "background", "rarest", "north", "south", "west", "east", "reflect_rows", "reflect_columns", "rotate180", "role_0", "role_1", "role_2", "role_3")
    programs = []
    for kind in ("component_relative", "neighborhood_roles", "row_column_roles"):
        possible: dict[tuple[object, ...], set[str]] = {}
        counts: Counter[tuple[object, ...]] = Counter()
        valid = True
        for grid, target in zip(inputs, targets):
            features = _cell_features(grid, kind)
            for row in range(len(grid)):
                for column in range(len(grid[0])):
                    feature = features[row][column]
                    actions = {name for name, output in _action_values(grid, row, column).items() if output == target[row][column]}
                    counts[feature] += 1
                    possible[feature] = actions if feature not in possible else possible[feature] & actions
                    if not possible[feature]:
                        valid = False
                        break
                if not valid:
                    break
            if not valid:
                break
        if not valid:
            continue
        changed = []
        for feature, actions in possible.items():
            action = next((name for name in priority if name in actions), None)
            if action is None:
                valid = False
                break
            if action != "keep":
                if counts[feature] < len(training_pairs):
                    valid = False
                    break
                changed.append((feature, action))
        if not valid or not changed or len(changed) > 32:
            continue
        program = RelationalCellProgram(kind, tuple(sorted(changed, key=repr)))
        if all(program.evaluate(source) == target for source, target in zip(inputs, targets)):
            programs.append(program)
    return tuple(sorted(programs, key=lambda program: (program.description_length, program.structural_key)))
