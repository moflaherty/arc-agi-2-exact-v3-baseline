"""Finite private expression grammar over already-authorized grid operations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


Grid = tuple[tuple[int, ...], ...]


class Axis(str, Enum):
    ROWS = "rows"
    COLUMNS = "columns"


class Operation(str, Enum):
    INPUT = "input"
    REFLECT = "reflect"
    CONCATENATE = "concatenate"
    PERIODIC_EXTEND = "periodic_extend"
    RECOLOR = "recolor"
    TILE_BY_SOURCE_EXTENT = "tile_by_source_extent"
    PERIODIC_TO_SHAPE = "periodic_to_shape"
    COLOR_MASK_RENDER = "color_mask_render"


@dataclass(frozen=True, slots=True)
class GridExpression:
    operation: Operation
    children: tuple["GridExpression", ...] = ()
    axis: Axis | None = None
    row_factor: int | None = None
    column_factor: int | None = None
    source_color: int | None = None
    target_color: int | None = None
    background_color: int | None = None

    def __post_init__(self) -> None:
        if type(self.operation) is not Operation or type(self.children) is not tuple:
            raise TypeError("expression requires exact operation and child tuple")
        if any(type(child) is not GridExpression for child in self.children):
            raise TypeError("expression children must be exact GridExpression values")

    @property
    def structural_key(self) -> str:
        child_keys = ",".join(child.structural_key for child in self.children)
        parameters = (
            self.axis.value if self.axis else "-",
            str(self.row_factor) if self.row_factor is not None else "-",
            str(self.column_factor) if self.column_factor is not None else "-",
            str(self.source_color) if self.source_color is not None else "-",
            str(self.target_color) if self.target_color is not None else "-",
            str(self.background_color) if self.background_color is not None else "-",
        )
        return f"{self.operation.value}[{'|'.join(parameters)}]({child_keys})"

    @property
    def description_length(self) -> int:
        return 1 + sum(child.description_length for child in self.children)


def _require_grid(grid: object) -> Grid:
    if type(grid) is not tuple or not grid or any(type(row) is not tuple or not row for row in grid):
        raise TypeError("grid must be one non-empty exact tuple of non-empty exact rows")
    width = len(grid[0])
    if any(len(row) != width or any(type(cell) is not int for cell in row) for row in grid):
        raise ValueError("grid must be rectangular and contain exact integers")
    return grid


def evaluate(expression: GridExpression, grid: Grid) -> Grid:
    grid = _require_grid(grid)
    if type(expression) is not GridExpression:
        raise TypeError("expression must be one exact GridExpression")
    if expression.operation is Operation.INPUT:
        return tuple(tuple(row) for row in grid)
    children = tuple(evaluate(child, grid) for child in expression.children)
    if expression.operation is Operation.REFLECT:
        if len(children) != 1 or type(expression.axis) is not Axis:
            raise ValueError("reflect requires one child and exact axis")
        return tuple(reversed(children[0])) if expression.axis is Axis.ROWS else tuple(tuple(reversed(row)) for row in children[0])
    if expression.operation is Operation.CONCATENATE:
        if not children or type(expression.axis) is not Axis:
            raise ValueError("concatenate requires children and exact axis")
        if expression.axis is Axis.ROWS:
            if len({len(row) for child in children for row in child}) != 1:
                raise ValueError("row concatenation requires identical widths")
            return tuple(row for child in children for row in child)
        if len({len(child) for child in children}) != 1:
            raise ValueError("column concatenation requires identical heights")
        return tuple(tuple(cell for child in children for cell in child[row]) for row in range(len(children[0])))
    if expression.operation is Operation.PERIODIC_EXTEND:
        if len(children) != 1 or type(expression.row_factor) is not int or type(expression.column_factor) is not int:
            raise ValueError("periodic extension requires one child and exact factors")
        source = children[0]
        return tuple(
            tuple(source[row % len(source)][column % len(source[0])] for column in range(len(source[0]) * expression.column_factor))
            for row in range(len(source) * expression.row_factor)
        )
    if expression.operation is Operation.TILE_BY_SOURCE_EXTENT:
        if len(children) != 1:
            raise ValueError("source-extent tiling requires one child")
        source = children[0]
        return tuple(
            tuple(source[row % len(source)][column % len(source[0])] for column in range(len(source[0]) ** 2))
            for row in range(len(source) ** 2)
        )
    if expression.operation is Operation.PERIODIC_TO_SHAPE:
        if len(children) != 1 or type(expression.row_factor) is not int or type(expression.column_factor) is not int:
            raise ValueError("periodic-to-shape requires one child and exact target dimensions")
        source = children[0]
        return tuple(
            tuple(source[row % len(source)][column % len(source[0])] for column in range(expression.column_factor))
            for row in range(expression.row_factor)
        )
    if expression.operation is Operation.COLOR_MASK_RENDER:
        if (
            len(children) != 1
            or type(expression.source_color) is not int
            or type(expression.target_color) is not int
            or type(expression.background_color) is not int
        ):
            raise ValueError("color-mask render requires one child and three exact colors")
        return tuple(
            tuple(expression.target_color if cell == expression.source_color else expression.background_color for cell in row)
            for row in children[0]
        )
    if expression.operation is Operation.RECOLOR:
        if len(children) != 1 or type(expression.source_color) is not int or type(expression.target_color) is not int:
            raise ValueError("recolor requires one child and exact colors")
        return tuple(tuple(expression.target_color if cell == expression.source_color else cell for cell in row) for row in children[0])
    raise ValueError("unsupported expression operation")
