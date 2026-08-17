"""Private atomic candidates for Development Vocabulary Wave 1."""

from __future__ import annotations

from arc_skill_engine.runtime.context import EpistemicContext
from arc_skill_engine.runtime.geometry import CoordinateFrame
from arc_skill_engine.runtime.values import GridValue, MaskValue

from ._construction import (
    derived_grid,
    exact_color_equal,
    fresh,
    ordered_dependencies,
    require_grid,
    require_mask,
    same_frame_basis,
)
from .model import Axis, ConcatenationPlacement, DevelopmentIdentityAuthority


def exact_mask_union(
    left: MaskValue,
    right: MaskValue,
    authority: DevelopmentIdentityAuthority,
) -> MaskValue:
    """Coordinate-wise union of exactly compatible masks."""

    left = require_mask(left, "left")
    right = require_mask(right, "right")
    if left.extent != right.extent or left.frame != right.frame:
        raise ValueError("mask union requires identical extent and frame")
    if left.context != right.context or left.runtime_revision != right.runtime_revision:
        raise ValueError("mask union requires identical context and runtime revision")
    cells = tuple(
        tuple(a or b for a, b in zip(left_row, right_row, strict=True))
        for left_row, right_row in zip(left.cells, right.cells, strict=True)
    )
    dependencies = tuple(dict.fromkeys((*left.dependencies, *right.dependencies)))
    return MaskValue(
        fresh(authority, "exact-mask-union:mask"),
        left.extent,
        left.frame,
        left.context,
        cells,
        fresh(authority, "exact-mask-union:derivation"),
        fresh(authority, "exact-mask-union:provenance"),
        dependencies,
        left.runtime_revision,
    )


def axis_aligned_segment_mask(
    *,
    frame: CoordinateFrame,
    context: EpistemicContext,
    start: tuple[int, int],
    end: tuple[int, int],
    authority: DevelopmentIdentityAuthority,
    runtime_revision: str,
) -> MaskValue:
    """Construct the inclusive mask between exact axis-aligned endpoints."""

    if type(frame) is not CoordinateFrame:
        raise TypeError("frame must be one exact CoordinateFrame")
    if type(context) is not EpistemicContext:
        raise TypeError("context must be one exact EpistemicContext")
    if type(start) is not tuple or type(end) is not tuple or len(start) != 2 or len(end) != 2:
        raise TypeError("segment endpoints must be exact coordinate pairs")
    if any(type(value) is not int for value in (*start, *end)):
        raise TypeError("segment coordinates must be exact integers")
    if start[0] != end[0] and start[1] != end[1]:
        raise ValueError("segment endpoints must share a row or column")
    if not all(
        0 <= row < frame.extent.height and 0 <= column < frame.extent.width
        for row, column in (start, end)
    ):
        raise ValueError("segment endpoints must be inside the exact frame")
    selected = set()
    if start[0] == end[0]:
        low, high = sorted((start[1], end[1]))
        selected.update((start[0], column) for column in range(low, high + 1))
    else:
        low, high = sorted((start[0], end[0]))
        selected.update((row, start[1]) for row in range(low, high + 1))
    cells = tuple(
        tuple((row, column) in selected for column in range(frame.extent.width))
        for row in range(frame.extent.height)
    )
    return MaskValue(
        fresh(authority, "axis-segment:mask"),
        frame.extent,
        frame,
        context,
        cells,
        fresh(authority, "axis-segment:derivation"),
        fresh(authority, "axis-segment:provenance"),
        (),
        runtime_revision,
    )


def concatenate_grids(
    grids: tuple[GridValue, ...],
    axis: Axis,
    authority: DevelopmentIdentityAuthority,
) -> tuple[GridValue, tuple[ConcatenationPlacement, ...]]:
    """Order-preserving concatenation of exactly compatible complete grids."""

    if type(grids) is not tuple or not grids:
        raise ValueError("concatenation requires a non-empty exact tuple of grids")
    if type(axis) is not Axis:
        raise TypeError("axis must be one exact Axis")
    operands = tuple(require_grid(grid, f"grids[{index}]") for index, grid in enumerate(grids))
    first = operands[0]
    for grid in operands[1:]:
        if grid.context != first.context or grid.runtime_revision != first.runtime_revision:
            raise ValueError("concatenation operands require identical context and runtime")
        if not same_frame_basis(first.frame, grid.frame):
            raise ValueError("concatenation operands require compatible frame bases")
        if axis is Axis.ROWS and grid.extent.width != first.extent.width:
            raise ValueError("row concatenation requires identical widths")
        if axis is Axis.COLUMNS and grid.extent.height != first.extent.height:
            raise ValueError("column concatenation requires identical heights")
    color_domain = []
    for grid in operands:
        for row in grid.cells:
            for color in row:
                for known in color_domain:
                    try:
                        same_token = color.token == known.token
                    except Exception as exc:
                        raise ValueError("color-domain comparison failed closed") from exc
                    if same_token and not exact_color_equal(color, known):
                        raise ValueError("concatenation color identity domains conflict")
                color_domain.append(color)
    if axis is Axis.ROWS:
        cells = tuple(row for grid in operands for row in grid.cells)
    else:
        cells = tuple(
            tuple(cell for grid in operands for cell in grid.cells[row])
            for row in range(first.extent.height)
        )
    output = derived_grid(
        cells=cells,
        context=first.context,
        dependencies=ordered_dependencies(operands),
        runtime_revision=first.runtime_revision,
        authority=authority,
        purpose="grid-concatenation",
    )
    placements = []
    row_offset = 0
    column_offset = 0
    for grid in operands:
        placements.append(ConcatenationPlacement(grid.reference, row_offset, column_offset))
        if axis is Axis.ROWS:
            row_offset += grid.extent.height
        else:
            column_offset += grid.extent.width
    return output, tuple(placements)
