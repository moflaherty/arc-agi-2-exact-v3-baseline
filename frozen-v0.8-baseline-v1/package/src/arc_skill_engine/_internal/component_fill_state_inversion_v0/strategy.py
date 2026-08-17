"""Private strategy approved by Issue #1475 OPTION_1."""

from __future__ import annotations

from collections.abc import Iterable

from arc_skill_engine._internal.development_vocabulary_v1 import DevelopmentIdentityAuthority
from arc_skill_engine._internal.development_vocabulary_v1._construction import (
    derived_grid,
    exact_color_equal,
    require_grid,
)
from arc_skill_engine._internal.development_vocabulary_v4 import (
    Connectivity,
    hollow_component_interior,
)
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from .model import ComponentPartition, ComponentSelector


Point = tuple[int, int]
Edit = tuple[frozenset[Point], ExactColor]
_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))
_EIGHT = _FOUR + ((-1, -1), (-1, 1), (1, -1), (1, 1))


def _offsets(connectivity: Connectivity) -> tuple[tuple[int, int], ...]:
    return _FOUR if connectivity is Connectivity.FOUR else _EIGHT


def _points(mask: MaskValue) -> frozenset[Point]:
    return frozenset(
        (row, column)
        for row in range(mask.extent.height)
        for column in range(mask.extent.width)
        if mask.cells[row][column]
    )


def _require_mask_compatible(grid: GridValue, mask: MaskValue, name: str) -> None:
    if type(mask) is not MaskValue:
        raise TypeError(f"{name} must be one exact MaskValue")
    if mask.extent != grid.extent or mask.frame != grid.frame:
        raise ValueError(f"{name} must share the grid extent and frame")
    if mask.context != grid.context or mask.runtime_revision != grid.runtime_revision:
        raise ValueError(f"{name} must share the grid context and runtime revision")


def _same_color(left: ExactColor, right: ExactColor) -> bool:
    return exact_color_equal(left, right)


def _token_equal(left: object, right: object) -> bool:
    try:
        return left == right
    except Exception as exc:
        raise ValueError("color-token comparison failed closed") from exc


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


def _adjacent(
    left: frozenset[Point],
    right: frozenset[Point],
    connectivities: tuple[Connectivity, Connectivity],
) -> bool:
    offsets = set(_offsets(connectivities[0])) | set(_offsets(connectivities[1]))
    return any(
        (row + delta_row, column + delta_column) in right
        for row, column in left
        for delta_row, delta_column in offsets
    )


def _strict_interior(
    component: frozenset[Point],
    height: int,
    width: int,
    connectivity: Connectivity,
) -> frozenset[Point]:
    result = set()
    for row, column in component:
        neighbors = tuple(
            (row + delta_row, column + delta_column)
            for delta_row, delta_column in _offsets(connectivity)
        )
        if all(
            0 <= candidate_row < height
            and 0 <= candidate_column < width
            and (candidate_row, candidate_column) in component
            for candidate_row, candidate_column in neighbors
        ):
            result.add((row, column))
    return frozenset(result)


def _validate_partition(
    grid: GridValue,
    partition: ComponentPartition,
    connectivity: Connectivity,
    background: ExactColor,
) -> tuple[tuple[MaskValue, frozenset[Point], ExactColor], ...]:
    if type(partition) is not ComponentPartition:
        raise TypeError("partition must be one exact ComponentPartition")
    if not partition.components:
        raise ValueError("component partition cannot be empty")
    background_cells = set()
    foreground_cells = set()
    for row in range(grid.extent.height):
        for column in range(grid.extent.width):
            cell = grid.cells[row][column]
            if _same_color(cell, background):
                background_cells.add((row, column))
            else:
                if _token_equal(cell.token, background.token):
                    raise ValueError("background token has a conflicting exact identity")
                foreground_cells.add((row, column))
    if not background_cells:
        raise ValueError("explicit background must occur in the input grid")

    observed = set()
    records = []
    for index, mask in enumerate(partition.components):
        _require_mask_compatible(grid, mask, f"partition component {index}")
        points = _points(mask)
        if not points:
            raise ValueError("partition components must be nonempty")
        if observed & points:
            raise ValueError("component partition masks must be pairwise disjoint")
        observed.update(points)
        if not _connected(points, connectivity):
            raise ValueError("partition component must be connected")
        first_row, first_column = min(points)
        color = grid.cells[first_row][first_column]
        if _same_color(color, background):
            raise ValueError("background cells cannot belong to a component")
        if any(not _same_color(grid.cells[row][column], color) for row, column in points):
            raise ValueError("partition component must be monochromatic")
        records.append((mask, points, color))
    if observed != foreground_cells:
        raise ValueError("component partition must cover exactly every foreground cell")

    for _, points, color in records:
        same_color_cells = frozenset(
            point
            for point in foreground_cells
            if _same_color(grid.cells[point[0]][point[1]], color)
        )
        pending = set(same_color_cells)
        seed = min(points)
        pending.remove(seed)
        maximal = {seed}
        stack = [seed]
        while stack:
            row, column = stack.pop()
            for delta_row, delta_column in _offsets(connectivity):
                neighbor = row + delta_row, column + delta_column
                if neighbor in pending:
                    pending.remove(neighbor)
                    maximal.add(neighbor)
                    stack.append(neighbor)
        if maximal != set(points):
            raise ValueError("partition component must be maximal for its exact color")
    return tuple(records)


def _selected_records(
    grid: GridValue,
    records: tuple[tuple[MaskValue, frozenset[Point], ExactColor], ...],
    selector: ComponentSelector,
) -> tuple[tuple[MaskValue, frozenset[Point], ExactColor], ...]:
    if type(selector) is not ComponentSelector:
        raise TypeError("selector must be one exact ComponentSelector")
    if not selector.components:
        raise ValueError("component selection cannot be empty")
    selected_points = []
    selected = []
    for index, mask in enumerate(selector.components):
        _require_mask_compatible(grid, mask, f"selector component {index}")
        points = _points(mask)
        if points in selected_points:
            raise ValueError("component selection cannot contain duplicates")
        selected_points.append(points)
        matches = [record for record in records if record[1] == points]
        if len(matches) != 1:
            raise ValueError("each selector mask must match exactly one partition component")
        selected.append(matches[0])
    return tuple(selected)


def _merge_edits(edits: Iterable[Edit]) -> dict[Point, ExactColor]:
    merged: dict[Point, ExactColor] = {}
    for points, target in edits:
        for point in points:
            if point in merged and not _same_color(merged[point], target):
                raise ValueError("overlapping edit masks require incompatible target colors")
            merged[point] = target
    return merged


def _palette(cells: tuple[tuple[ExactColor, ...], ...]) -> tuple[ExactColor, ...]:
    result = []
    for row in cells:
        for color in row:
            if not any(_same_color(color, known) for known in result):
                result.append(color)
    return tuple(result)


def component_fill_state_inversion(
    grid: GridValue,
    partition: ComponentPartition,
    selector: ComponentSelector,
    component_connectivity: Connectivity,
    reachability_connectivity: Connectivity,
    background: ExactColor,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Invert selected connected components from one immutable pre-edit snapshot."""

    grid = require_grid(grid)
    if type(component_connectivity) is not Connectivity:
        raise TypeError("component connectivity must be one exact Connectivity")
    if type(reachability_connectivity) is not Connectivity:
        raise TypeError("reachability connectivity must be one exact Connectivity")
    if type(background) is not ExactColor:
        raise TypeError("background must be one exact ExactColor")
    if background.runtime_revision != grid.runtime_revision:
        raise ValueError("background must share the grid runtime revision")
    if not callable(getattr(authority, "allocate_subject", None)):
        raise TypeError("authority must provide exact private identity allocation")

    records = _validate_partition(grid, partition, component_connectivity, background)
    selected = _selected_records(grid, records, selector)
    for left_index, (_, left, _) in enumerate(selected):
        for _, right, _ in selected[left_index + 1 :]:
            if _adjacent(
                left,
                right,
                (component_connectivity, reachability_connectivity),
            ):
                raise ValueError("selected components cannot touch under declared topology")

    foreground = frozenset(point for _, points, _ in records for point in points)
    edits = []
    for mask, component, component_color in selected:
        enclosed_mask = hollow_component_interior(
            grid,
            mask,
            reachability_connectivity,
            authority,
        )
        enclosed = _points(enclosed_mask)
        if enclosed & foreground:
            raise ValueError("selected component encloses another foreground component")
        if any(
            not _same_color(grid.cells[row][column], background)
            for row, column in enclosed
        ):
            raise ValueError("enclosed complement must contain only explicit background")
        strict = _strict_interior(
            component,
            grid.extent.height,
            grid.extent.width,
            component_connectivity,
        )
        if enclosed and strict:
            raise ValueError("hollow and filled classifications are both applicable")
        if enclosed:
            edits.append((enclosed, component_color))
        elif strict:
            edits.append((strict, background))
        else:
            raise ValueError("STATE_UNDEFINED")

    merged = _merge_edits(edits)
    output_cells = tuple(
        tuple(merged.get((row, column), grid.cells[row][column]) for column in range(grid.extent.width))
        for row in range(grid.extent.height)
    )
    input_palette = _palette(grid.cells)
    output_palette = _palette(output_cells)
    if len(input_palette) != len(output_palette) or any(
        not any(_same_color(color, candidate) for candidate in output_palette)
        for color in input_palette
    ):
        raise ValueError("fill-state inversion must preserve the exact palette domain")
    return derived_grid(
        cells=output_cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="component-fill-state-inversion",
    )
