"""Shared fail-closed helpers for private Wave 4 vocabulary."""

from __future__ import annotations

from arc_skill_engine._internal.development_vocabulary_v1._construction import (
    exact_color_equal,
    require_grid,
    require_mask,
)
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue


Point = tuple[int, int]


def require_compatible(grid: GridValue, mask: MaskValue, name: str = "mask") -> None:
    grid = require_grid(grid)
    mask = require_mask(mask, name)
    if grid.extent != mask.extent or grid.frame != mask.frame:
        raise ValueError(f"{name} must share the grid's exact extent and frame")
    if grid.context != mask.context or grid.runtime_revision != mask.runtime_revision:
        raise ValueError(f"{name} must share the grid's exact context and runtime revision")


def points(mask: MaskValue) -> tuple[Point, ...]:
    mask = require_mask(mask)
    return tuple(
        (row, column)
        for row in range(mask.extent.height)
        for column in range(mask.extent.width)
        if mask.cells[row][column]
    )


def require_exact_color_revision(color: ExactColor, revision: str, name: str) -> None:
    if type(color) is not ExactColor:
        raise TypeError(f"{name} must be one exact ExactColor")
    if color.runtime_revision != revision:
        raise ValueError(f"{name} must share the exact runtime revision")


def color_matches(left: ExactColor, right: ExactColor) -> bool:
    return exact_color_equal(left, right)
