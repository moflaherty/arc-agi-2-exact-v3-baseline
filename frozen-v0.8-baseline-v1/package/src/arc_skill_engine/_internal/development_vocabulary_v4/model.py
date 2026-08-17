"""Strict private records for the Issue #1456 six-concept tranche."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TypeAlias

from arc_skill_engine.runtime.values import ExactColor, MaskValue


class PathOrientation(str, Enum):
    """Direction in which a one-cell-wide monotone digital path is traversed."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class Side(str, Enum):
    LEFT = "left"
    RIGHT = "right"


class Direction(str, Enum):
    UP = "up"
    UP_RIGHT = "up_right"
    RIGHT = "right"
    DOWN_RIGHT = "down_right"
    DOWN = "down"
    DOWN_LEFT = "down_left"
    LEFT = "left"
    UP_LEFT = "up_left"


class Connectivity(int, Enum):
    FOUR = 4
    EIGHT = 8


class SortDirection(str, Enum):
    ASCENDING = "ascending"
    DESCENDING = "descending"


class TiePolicy(str, Enum):
    REJECT = "reject"
    PRESERVE_INPUT = "preserve_input"


@dataclass(frozen=True, slots=True)
class MulticolorObject:
    """One spatially connected object retaining exact per-cell colors."""

    mask: MaskValue
    color_cells: tuple[tuple[int, int, ExactColor], ...]
    cardinality: int
    bounds: tuple[int, int, int, int]

    def __post_init__(self) -> None:
        if type(self.mask) is not MaskValue:
            raise TypeError("multicolor object mask must be one exact MaskValue")
        if type(self.color_cells) is not tuple or not self.color_cells:
            raise ValueError("multicolor object requires nonempty exact color cells")
        for cell in self.color_cells:
            if type(cell) is not tuple or len(cell) != 3:
                raise TypeError("multicolor object cells must be exact row-column-color triples")
            row, column, color = cell
            if type(row) is not int or type(column) is not int or type(color) is not ExactColor:
                raise TypeError("multicolor object cells require exact coordinates and colors")
            if not self.mask.selected_at(row, column):
                raise ValueError("multicolor object color cells must match its mask")
        selected = sum(value for row in self.mask.cells for value in row)
        if type(self.cardinality) is not int or self.cardinality <= 0:
            raise ValueError("multicolor object cardinality must be positive")
        if self.cardinality != len(self.color_cells) or self.cardinality != selected:
            raise ValueError("multicolor object cardinality must match exact retained cells")
        if (
            type(self.bounds) is not tuple
            or len(self.bounds) != 4
            or any(type(value) is not int for value in self.bounds)
        ):
            raise TypeError("multicolor object bounds must be four exact integers")
        rows = [cell[0] for cell in self.color_cells]
        columns = [cell[1] for cell in self.color_cells]
        if self.bounds != (min(rows), max(rows) + 1, min(columns), max(columns) + 1):
            raise ValueError("multicolor object bounds must exactly enclose retained cells")


ObjectValue: TypeAlias = MaskValue | MulticolorObject
RelationalScalar: TypeAlias = int | tuple[int, ...]


@dataclass(frozen=True, slots=True)
class RelationalKey:
    """Input-aligned exact scalar or tuple keys for one object collection."""

    values: tuple[RelationalScalar, ...]

    def __post_init__(self) -> None:
        if type(self.values) is not tuple or not self.values:
            raise ValueError("relational key requires a nonempty exact tuple")
        for value in self.values:
            if type(value) is int:
                continue
            if (
                type(value) is not tuple
                or not value
                or any(type(member) is not int for member in value)
            ):
                raise TypeError("relational key values must be exact integers or integer tuples")

    def normalized(self) -> tuple[tuple[int, ...], ...]:
        return tuple((value,) if type(value) is int else value for value in self.values)


@dataclass(frozen=True, slots=True)
class ColoredMask:
    """One candidate layer mask with its exact visible color."""

    mask: MaskValue
    color: ExactColor

    def __post_init__(self) -> None:
        if type(self.mask) is not MaskValue or type(self.color) is not ExactColor:
            raise TypeError("colored mask requires one exact mask and color")
        if self.mask.runtime_revision != self.color.runtime_revision:
            raise ValueError("colored mask and color must share one exact runtime revision")
