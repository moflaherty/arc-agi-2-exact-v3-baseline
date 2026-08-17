"""Private records for the Issue #1437 development vocabulary tranche."""

from __future__ import annotations

from enum import Enum


class ShapeTransform(str, Enum):
    """Exact finite shape bijections; translation normalization is implicit."""

    IDENTITY = "identity"
    ROTATE_90 = "rotate_90"
    ROTATE_180 = "rotate_180"
    ROTATE_270 = "rotate_270"
    REFLECT_ROWS = "reflect_rows"
    REFLECT_COLUMNS = "reflect_columns"
    REFLECT_MAIN_DIAGONAL = "reflect_main_diagonal"
    REFLECT_ANTI_DIAGONAL = "reflect_anti_diagonal"


class ZeroPolicy(str, Enum):
    """Explicit rendering behavior for a zero unary measure."""

    REJECT = "reject"
    SINGLE_BACKGROUND_CELL = "single_background_cell"
