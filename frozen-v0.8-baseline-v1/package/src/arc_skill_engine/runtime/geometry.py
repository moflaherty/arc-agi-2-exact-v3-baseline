"""Bounded exact geometry values for the shared symbolic runtime."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .context import EpistemicContext
from .references import ExactSubjectReference

RUNTIME_V0_1_0 = "v0.1.0"
RUNTIME_V0_2_0 = "v0.2.0"


def _exact_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an exact integer")
    return value


@dataclass(frozen=True, slots=True)
class Extent:
    height: int
    width: int

    def __post_init__(self) -> None:
        height = _exact_int("height", self.height)
        width = _exact_int("width", self.width)
        if height <= 0 or width <= 0:
            raise ValueError("extent dimensions must be positive")


class RowAxis(str, Enum):
    DOWN = "down"


class ColumnAxis(str, Enum):
    RIGHT = "right"


@dataclass(frozen=True, slots=True)
class CoordinateFrame:
    reference: ExactSubjectReference
    extent: Extent
    origin_row: int = 0
    origin_col: int = 0
    row_axis: RowAxis = RowAxis.DOWN
    column_axis: ColumnAxis = ColumnAxis.RIGHT

    def __post_init__(self) -> None:
        _exact_int("origin_row", self.origin_row)
        _exact_int("origin_col", self.origin_col)
        if self.origin_row != 0 or self.origin_col != 0:
            raise ValueError("runtime supports only zero-based frames")
        if self.row_axis is not RowAxis.DOWN or self.column_axis is not ColumnAxis.RIGHT:
            raise ValueError("runtime supports only row-down/column-right frames")


@dataclass(frozen=True, slots=True)
class RectangularBounds:
    reference: ExactSubjectReference
    frame: CoordinateFrame
    context: EpistemicContext
    r0: int
    r1: int
    c0: int
    c1: int

    def __post_init__(self) -> None:
        for name in ("r0", "r1", "c0", "c1"):
            _exact_int(name, getattr(self, name))
        if self.r0 < 0 or self.c0 < 0:
            raise ValueError("bounds coordinates cannot be negative")
        if self.r0 >= self.r1 or self.c0 >= self.c1:
            raise ValueError("bounds must have positive half-open area")
        if self.r1 > self.frame.extent.height or self.c1 > self.frame.extent.width:
            raise ValueError("bounds must be fully inside their exact frame")

    @property
    def extent(self) -> Extent:
        return Extent(self.r1 - self.r0, self.c1 - self.c0)

    def contains(self, row: int, col: int) -> bool:
        _exact_int("row", row)
        _exact_int("col", col)
        return self.r0 <= row < self.r1 and self.c0 <= col < self.c1


@dataclass(frozen=True, slots=True)
class TranslationMapping:
    reference: ExactSubjectReference
    source_frame: CoordinateFrame
    target_frame: CoordinateFrame
    source_bounds: RectangularBounds
    context: EpistemicContext
    row_offset: int
    col_offset: int
    derivation_reference: ExactSubjectReference | None = None
    provenance_reference: ExactSubjectReference | None = None
    runtime_revision: str = RUNTIME_V0_1_0

    def __post_init__(self) -> None:
        _exact_int("row_offset", self.row_offset)
        _exact_int("col_offset", self.col_offset)
        if self.runtime_revision not in (RUNTIME_V0_1_0, RUNTIME_V0_2_0):
            raise ValueError("unsupported translation-mapping runtime revision")
        if self.source_bounds.frame != self.source_frame:
            raise ValueError("source bounds must use the exact source frame")
        if self.source_bounds.context != self.context:
            raise ValueError("mapping and source bounds contexts must match exactly")
        if self.target_frame.extent != self.source_bounds.extent:
            raise ValueError("target extent must equal the restricted source extent")
        if self.row_offset != -self.source_bounds.r0:
            raise ValueError("row offset must map source r0 to target row zero")
        if self.col_offset != -self.source_bounds.c0:
            raise ValueError("column offset must map source c0 to target column zero")
        if self.runtime_revision == RUNTIME_V0_2_0:
            if not isinstance(self.derivation_reference, ExactSubjectReference):
                raise TypeError("v0.2.0 mapping requires an exact derivation subject")
            if not isinstance(self.provenance_reference, ExactSubjectReference):
                raise TypeError("v0.2.0 mapping requires an exact provenance subject")
        elif self.derivation_reference is not None or self.provenance_reference is not None:
            raise ValueError("v0.1.0 mapping cannot be silently reinterpreted as v0.2.0")

    def source_to_target(self, row: int, col: int) -> tuple[int, int]:
        if not self.source_bounds.contains(row, col):
            raise ValueError("source coordinate is outside the declared mapping domain")
        return row + self.row_offset, col + self.col_offset

    def target_to_source(self, row: int, col: int) -> tuple[int, int]:
        _exact_int("row", row)
        _exact_int("col", col)
        if not (0 <= row < self.target_frame.extent.height):
            raise ValueError("target row is outside the declared mapping domain")
        if not (0 <= col < self.target_frame.extent.width):
            raise ValueError("target column is outside the declared mapping domain")
        return row - self.row_offset, col - self.col_offset
