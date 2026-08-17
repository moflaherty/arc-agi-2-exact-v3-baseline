"""Private occupancy-stopped anchor rays approved by Issue #1477."""

from __future__ import annotations

from dataclasses import dataclass

from arc_skill_engine._internal.development_vocabulary_v1 import (
    DevelopmentIdentityAuthority,
)
from arc_skill_engine._internal.development_vocabulary_v1._construction import (
    derived_grid,
    exact_color_equal,
    require_grid,
)
from arc_skill_engine._internal.development_vocabulary_v4 import Connectivity
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from .model import AnchorRaySpec, AnchorSelector, Point, RayDirection, RayPaintColorPolicy


_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))
_EIGHT = _FOUR + ((-1, -1), (-1, 1), (1, -1), (1, 1))


@dataclass(frozen=True, slots=True)
class _Anchor:
    points: frozenset[Point]
    launch: Point
    directions: tuple[RayDirection, ...]
    color: ExactColor


def _offsets(connectivity: Connectivity) -> tuple[Point, ...]:
    return _FOUR if connectivity is Connectivity.FOUR else _EIGHT


def _points(mask: MaskValue) -> frozenset[Point]:
    return frozenset(
        (row, column)
        for row in range(mask.extent.height)
        for column in range(mask.extent.width)
        if mask.cells[row][column]
    )


def _same_color(left: ExactColor, right: ExactColor) -> bool:
    return exact_color_equal(left, right)


def _token_equal(left: object, right: object) -> bool:
    try:
        return left == right
    except Exception as exc:
        raise ValueError("color-token comparison failed closed") from exc


def _require_mask_compatible(grid: GridValue, mask: MaskValue, name: str) -> None:
    if type(mask) is not MaskValue:
        raise TypeError(f"{name} must be one exact MaskValue")
    if mask.extent != grid.extent or mask.frame != grid.frame:
        raise ValueError(f"{name} must share the grid extent and frame")
    if mask.context != grid.context or mask.runtime_revision != grid.runtime_revision:
        raise ValueError(f"{name} must share the grid context and runtime revision")


def _connected(points: frozenset[Point], connectivity: Connectivity) -> bool:
    pending = set(points)
    if not pending:
        return False
    stack = [pending.pop()]
    while stack:
        row, column = stack.pop()
        for delta_row, delta_column in _offsets(connectivity):
            neighbor = row + delta_row, column + delta_column
            if neighbor in pending:
                pending.remove(neighbor)
                stack.append(neighbor)
    return not pending


def _maximal_component(
    grid: GridValue,
    seed: Point,
    color: ExactColor,
    connectivity: Connectivity,
) -> frozenset[Point]:
    same_color = {
        (row, column)
        for row in range(grid.extent.height)
        for column in range(grid.extent.width)
        if _same_color(grid.cells[row][column], color)
    }
    same_color.remove(seed)
    result = {seed}
    stack = [seed]
    while stack:
        row, column = stack.pop()
        for delta_row, delta_column in _offsets(connectivity):
            neighbor = row + delta_row, column + delta_column
            if neighbor in same_color:
                same_color.remove(neighbor)
                result.add(neighbor)
                stack.append(neighbor)
    return frozenset(result)


def _validate_anchors(
    grid: GridValue,
    selector: AnchorSelector,
    connectivity: Connectivity,
    background: ExactColor,
) -> tuple[_Anchor, ...]:
    if type(selector) is not AnchorSelector:
        raise TypeError("anchor selector must be one exact AnchorSelector")
    if not selector.anchors:
        raise ValueError("anchor selector cannot be empty")
    observed: set[Point] = set()
    result = []
    for index, spec in enumerate(selector.anchors):
        if type(spec) is not AnchorRaySpec:
            raise TypeError("anchor selector members must be exact AnchorRaySpec values")
        _require_mask_compatible(grid, spec.component, f"anchor component {index}")
        points = _points(spec.component)
        if not points:
            raise ValueError("anchor component cannot be empty")
        if observed & points:
            raise ValueError("anchor component masks must be pairwise disjoint")
        observed.update(points)
        if not _connected(points, connectivity):
            raise ValueError("anchor component must be connected")
        first_row, first_column = min(points)
        color = grid.cells[first_row][first_column]
        if _same_color(color, background):
            raise ValueError("background cells cannot belong to an anchor")
        if _token_equal(color.token, background.token):
            raise ValueError("background token has a conflicting exact identity")
        if any(not _same_color(grid.cells[row][column], color) for row, column in points):
            raise ValueError("anchor component must be monochromatic")
        if _maximal_component(grid, min(points), color, connectivity) != points:
            raise ValueError("anchor mask must contain one complete maximal component")
        if spec.launch not in points:
            raise ValueError("anchor launch must be a member of its complete mask")
        if not spec.directions:
            raise ValueError("anchor direction policy cannot be empty")
        if len(set(spec.directions)) != len(spec.directions):
            raise ValueError("anchor direction policy cannot contain duplicates")
        result.append(_Anchor(points, spec.launch, spec.directions, color))
    return tuple(result)


def occupancy_stopped_anchor_ray(
    grid: GridValue,
    anchors: AnchorSelector,
    anchor_connectivity: Connectivity,
    background: ExactColor,
    paint_color_policy: RayPaintColorPolicy,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Render explicit anchor rays against one immutable occupancy snapshot."""

    grid = require_grid(grid)
    if type(anchor_connectivity) is not Connectivity:
        raise TypeError("anchor connectivity must be one exact Connectivity")
    if type(background) is not ExactColor:
        raise TypeError("background must be one exact ExactColor")
    if background.runtime_revision != grid.runtime_revision:
        raise ValueError("background must share the grid runtime revision")
    if type(paint_color_policy) is not RayPaintColorPolicy:
        raise TypeError("paint policy must be one exact RayPaintColorPolicy")
    if paint_color_policy is not RayPaintColorPolicy.ANCHOR_COMPONENT_COLOR:
        raise ValueError("unsupported ray paint-color policy")
    if not callable(getattr(authority, "allocate_subject", None)):
        raise TypeError("authority must provide exact private identity allocation")
    if not any(_same_color(cell, background) for row in grid.cells for cell in row):
        raise ValueError("explicit background must occur in the input grid")
    if any(
        _token_equal(cell.token, background.token)
        and not _same_color(cell, background)
        for row in grid.cells
        for cell in row
    ):
        raise ValueError("background token has a conflicting exact identity")

    selected = _validate_anchors(grid, anchors, anchor_connectivity, background)
    occupied = frozenset(
        (row, column)
        for row in range(grid.extent.height)
        for column in range(grid.extent.width)
        if not _same_color(grid.cells[row][column], background)
    )
    claimed: set[Point] = set()
    planned: list[tuple[frozenset[Point], ExactColor]] = []
    for anchor in sorted(selected, key=lambda value: min(value.points)):
        for direction in sorted(anchor.directions, key=lambda value: value.value):
            delta_row, delta_column = direction.value
            cursor = anchor.launch[0] + delta_row, anchor.launch[1] + delta_column
            path: set[Point] = set()
            while (
                0 <= cursor[0] < grid.extent.height
                and 0 <= cursor[1] < grid.extent.width
                and cursor not in occupied
            ):
                if not _same_color(grid.cells[cursor[0]][cursor[1]], background):
                    raise ValueError("ray may traverse only original-background cells")
                path.add(cursor)
                cursor = cursor[0] + delta_row, cursor[1] + delta_column
            if not path:
                raise ValueError("zero-length ray is not permitted")
            if path & claimed:
                raise ValueError("independently planned ray paths conflict")
            claimed.update(path)
            planned.append((frozenset(path), anchor.color))

    edits = {point: color for path, color in planned for point in path}
    if set(edits) & set(occupied):
        raise ValueError("ray edits cannot include originally occupied cells")
    output_cells = tuple(
        tuple(
            edits.get((row, column), grid.cells[row][column])
            for column in range(grid.extent.width)
        )
        for row in range(grid.extent.height)
    )
    if any(
        not _same_color(output_cells[row][column], grid.cells[row][column])
        for row, column in occupied
    ):
        raise ValueError("original occupied cells, including anchors, must be unchanged")
    return derived_grid(
        cells=output_cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="occupancy-stopped-anchor-ray",
    )
