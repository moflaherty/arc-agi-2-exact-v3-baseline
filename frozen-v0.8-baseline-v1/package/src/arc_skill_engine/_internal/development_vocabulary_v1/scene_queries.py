"""Private deterministic Scene queries approved by Development Vocabulary Wave 1."""

from __future__ import annotations

from collections import deque

from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from ._construction import exact_color_equal, mask_from_cells, require_grid
from .model import DevelopmentIdentityAuthority, MonochromeComponent


def exact_color_equality_mask(
    grid: GridValue,
    color: ExactColor,
    authority: DevelopmentIdentityAuthority,
) -> MaskValue:
    """Return the exact mask of cells equal to one governed color identity."""

    grid = require_grid(grid)
    if type(color) is not ExactColor:
        raise TypeError("color must be one exact ExactColor")
    if color.runtime_revision != grid.runtime_revision:
        raise ValueError("color and grid runtime revisions must match exactly")
    cells = tuple(
        tuple(exact_color_equal(value, color) for value in row)
        for row in grid.cells
    )
    return mask_from_cells(grid, cells, authority, "exact-color-equality")


def monochrome_components_four(
    grid: GridValue,
    color: ExactColor,
    authority: DevelopmentIdentityAuthority,
) -> tuple[MonochromeComponent, ...]:
    """Materialize row-major maximal 4-connected components of one exact color."""

    grid = require_grid(grid)
    selected = exact_color_equality_mask(grid, color, authority)
    unseen = {
        (row, column)
        for row in range(grid.extent.height)
        for column in range(grid.extent.width)
        if selected.cells[row][column]
    }
    components: list[MonochromeComponent] = []
    while unseen:
        seed = min(unseen)
        unseen.remove(seed)
        points = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for neighbor in (
                (row - 1, column),
                (row + 1, column),
                (row, column - 1),
                (row, column + 1),
            ):
                if neighbor in unseen:
                    unseen.remove(neighbor)
                    points.add(neighbor)
                    queue.append(neighbor)
        rows = [point[0] for point in points]
        columns = [point[1] for point in points]
        bounds = min(rows), max(rows) + 1, min(columns), max(columns) + 1
        cells = tuple(
            tuple((row, column) in points for column in range(grid.extent.width))
            for row in range(grid.extent.height)
        )
        mask = mask_from_cells(grid, cells, authority, "monochrome-component")
        area = (bounds[1] - bounds[0]) * (bounds[3] - bounds[2])
        components.append(
            MonochromeComponent(color, mask, len(points), bounds, len(points) == area)
        )
    return tuple(components)
