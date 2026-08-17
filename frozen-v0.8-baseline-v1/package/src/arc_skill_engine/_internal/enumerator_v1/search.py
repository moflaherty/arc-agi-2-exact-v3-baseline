"""Memoized enumeration of reviewed private grid compositions."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import time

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
    transpose = tuple(tuple(grid[row][column] for row in range(len(grid))) for column in range(len(grid[0])))
    if name == "transpose":
        return transpose
    if name == "rotate90":
        return tuple(tuple(reversed(row)) for row in transpose)
    if name == "rotate270":
        return tuple(reversed(transpose))
    if name == "anti_transpose":
        return tuple(tuple(reversed(row)) for row in reversed(transpose))
    raise ValueError("unknown transform")


def _combine(left: Grid, right: Grid, operation: str, background: int) -> Grid:
    if (len(left), len(left[0])) != (len(right), len(right[0])):
        raise ValueError("shape mismatch")
    result = []
    for left_row, right_row in zip(left, right, strict=True):
        row = []
        for first, second in zip(left_row, right_row, strict=True):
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


def _background(grid: Grid) -> int:
    counts = Counter(cell for row in grid for cell in row)
    return min(counts, key=lambda color: (-counts[color], color))


def _infer_mapping(values: tuple[Grid, ...], targets: tuple[Grid, ...]) -> tuple[tuple[int, int], ...] | None:
    mapping: dict[int, int] = {}
    for value, target in zip(values, targets, strict=True):
        if (len(value), len(value[0])) != (len(target), len(target[0])):
            return None
        for value_row, target_row in zip(value, target, strict=True):
            for source, output in zip(value_row, target_row, strict=True):
                if source in mapping and mapping[source] != output:
                    return None
                mapping[source] = output
    return tuple(sorted((source, output) for source, output in mapping.items() if source != output))


@dataclass(frozen=True, slots=True)
class GridExpression:
    operation: str
    left: GridExpression | None = None
    right: GridExpression | None = None

    @property
    def structural_key(self) -> str:
        if self.left is None:
            return self.operation
        return f"{self.operation}({self.left.structural_key},{self.right.structural_key})"

    @property
    def description_length(self) -> int:
        if self.left is None:
            return 0 if self.operation == "identity" else 1
        assert self.right is not None
        return 1 + self.left.description_length + self.right.description_length

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.left is None:
            return _transform(grid, self.operation)
        assert self.right is not None
        return _combine(
            self.left.evaluate(grid), self.right.evaluate(grid), self.operation, _background(grid)
        )


@dataclass(frozen=True, slots=True)
class SynthesizedProgram:
    expression: GridExpression
    color_map: tuple[tuple[int, int], ...]

    @property
    def structural_key(self) -> str:
        return f"enumerated:{self.expression.structural_key}:map={self.color_map}"

    @property
    def description_length(self) -> int:
        return self.expression.description_length + len(self.color_map)

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        result = self.expression.evaluate(value)
        mapping = dict(self.color_map)
        return tuple(tuple(mapping.get(cell, cell) for cell in row) for row in result)


@dataclass(frozen=True, slots=True)
class EnumerationResult:
    programs: tuple[SynthesizedProgram, ...]
    unique_states: int
    duplicate_states: int
    pruned_shape: int
    budget_exhausted: bool
    elapsed_seconds: float


def enumerate_programs(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    *,
    max_depth: int = 2,
    max_states: int = 50_000,
    timeout_seconds: float = 10.0,
) -> EnumerationResult:
    """Enumerate nested transform/set expressions in description-length layers."""

    started = time.monotonic()
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    target_shapes = tuple((len(grid), len(grid[0])) for grid in targets)
    transforms = (
        "identity",
        "reflect_rows",
        "reflect_columns",
        "rotate180",
        "transpose",
        "rotate90",
        "rotate270",
        "anti_transpose",
    )
    operations = (
        "union_left",
        "union_right",
        "intersection_left",
        "intersection_right",
        "xor_left",
        "xor_right",
        "agreement",
        "difference_left",
        "difference_right",
    )
    seen: dict[tuple[Grid, ...], GridExpression] = {}
    frontier: list[tuple[tuple[Grid, ...], GridExpression]] = []
    duplicates = 0
    pruned_shape = 0
    programs: dict[str, SynthesizedProgram] = {}

    def accept(values: tuple[Grid, ...], expression: GridExpression) -> None:
        nonlocal duplicates, pruned_shape
        if values in seen:
            duplicates += 1
            return
        seen[values] = expression
        frontier.append((values, expression))
        shapes = tuple((len(grid), len(grid[0])) for grid in values)
        if shapes != target_shapes:
            pruned_shape += 1
            return
        mapping = _infer_mapping(values, targets)
        if mapping is not None:
            program = SynthesizedProgram(expression, mapping)
            programs[program.structural_key] = program

    for transform in transforms:
        accept(tuple(_transform(grid, transform) for grid in inputs), GridExpression(transform))
    bases = tuple(frontier)
    current = tuple(frontier)
    for _ in range(max_depth):
        if len(seen) >= max_states or time.monotonic() - started >= timeout_seconds:
            break
        frontier = []
        for left_values, left_expression in current:
            for right_values, right_expression in bases:
                for operation in operations:
                    if len(seen) >= max_states or time.monotonic() - started >= timeout_seconds:
                        break
                    try:
                        values = tuple(
                            _combine(left, right, operation, _background(source))
                            for left, right, source in zip(left_values, right_values, inputs, strict=True)
                        )
                    except ValueError:
                        pruned_shape += 1
                        continue
                    accept(values, GridExpression(operation, left_expression, right_expression))
        current = tuple(frontier)
        if not current:
            break
    elapsed = time.monotonic() - started
    exhausted = len(seen) >= max_states or elapsed >= timeout_seconds
    ordered = tuple(
        sorted(programs.values(), key=lambda item: (item.description_length, item.structural_key))
    )
    return EnumerationResult(ordered, len(seen), duplicates, pruned_shape, exhausted, elapsed)
