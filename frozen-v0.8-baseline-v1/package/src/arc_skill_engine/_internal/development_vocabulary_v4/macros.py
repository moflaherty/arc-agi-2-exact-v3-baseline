"""Fixed private compositions approved by Issue #1456 OPTION_1."""

from __future__ import annotations

from arc_skill_engine._internal.development_vocabulary_v1 import DevelopmentIdentityAuthority
from arc_skill_engine._internal.development_vocabulary_v1._construction import (
    derived_grid,
    ordered_dependencies,
)
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from ._support import points, require_compatible, require_exact_color_revision
from .model import Direction


_DELTAS = {
    Direction.UP: (-1, 0),
    Direction.UP_RIGHT: (-1, 1),
    Direction.RIGHT: (0, 1),
    Direction.DOWN_RIGHT: (1, 1),
    Direction.DOWN: (1, 0),
    Direction.DOWN_LEFT: (1, -1),
    Direction.LEFT: (0, -1),
    Direction.UP_LEFT: (-1, -1),
}


def directed_ray_to_boundary(
    grid: GridValue,
    anchors: MaskValue,
    directions: tuple[Direction, ...],
    color: ExactColor,
    include_source: bool,
    include_boundary: bool,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Render explicit cardinal or diagonal anchor rays to the canvas boundary."""

    require_compatible(grid, anchors, "anchors")
    if type(directions) is not tuple or not directions:
        raise ValueError("ray directions must be one nonempty exact tuple")
    if any(type(direction) is not Direction for direction in directions):
        raise TypeError("ray directions must contain exact Direction values")
    if len(set(directions)) != len(directions):
        raise ValueError("ray directions must be unique")
    if type(include_source) is not bool or type(include_boundary) is not bool:
        raise TypeError("ray endpoint policies must be exact booleans")
    require_exact_color_revision(color, grid.runtime_revision, "ray color")
    anchor_points = points(anchors)
    if not anchor_points:
        raise ValueError("ray rendering requires nonempty anchors")
    selected: set[tuple[int, int]] = set()
    for start_row, start_column in anchor_points:
        for direction in directions:
            delta_row, delta_column = _DELTAS[direction]
            ray = []
            row, column = start_row, start_column
            while 0 <= row < grid.extent.height and 0 <= column < grid.extent.width:
                ray.append((row, column))
                row += delta_row
                column += delta_column
            if not include_source:
                ray = ray[1:]
            if not include_boundary and ray:
                ray = ray[:-1]
            selected.update(ray)
    cells = tuple(
        tuple(
            color if (row, column) in selected else grid.cells[row][column]
            for column in range(grid.extent.width)
        )
        for row in range(grid.extent.height)
    )
    return derived_grid(
        cells=cells,
        context=grid.context,
        dependencies=ordered_dependencies((grid,)),
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="directed-ray-to-boundary",
    )
