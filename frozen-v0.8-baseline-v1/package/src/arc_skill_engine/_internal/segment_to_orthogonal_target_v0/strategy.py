"""Private segment-to-orthogonal-target strategy approved by Issue #1477."""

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
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from .model import (
    ComponentPartition,
    ComponentSelector,
    SegmentPaintColorPolicy,
    TargetSelector,
)


Point = tuple[int, int]
_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))


@dataclass(frozen=True, slots=True)
class _Component:
    mask: MaskValue
    points: frozenset[Point]
    color: ExactColor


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


def _connected(points: frozenset[Point]) -> bool:
    pending = set(points)
    if not pending:
        return False
    stack = [pending.pop()]
    while stack:
        row, column = stack.pop()
        for delta_row, delta_column in _FOUR:
            neighbor = row + delta_row, column + delta_column
            if neighbor in pending:
                pending.remove(neighbor)
                stack.append(neighbor)
    return not pending


def _validate_partition(
    grid: GridValue,
    partition: ComponentPartition,
    background: ExactColor,
) -> tuple[_Component, ...]:
    if type(partition) is not ComponentPartition:
        raise TypeError("partition must be one exact ComponentPartition")
    if not partition.components:
        raise ValueError("component partition cannot be empty")

    background_cells: set[Point] = set()
    foreground_cells: set[Point] = set()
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

    observed: set[Point] = set()
    records = []
    for index, mask in enumerate(partition.components):
        _require_mask_compatible(grid, mask, f"partition component {index}")
        points = _points(mask)
        if not points:
            raise ValueError("partition components must be nonempty")
        if observed & points:
            raise ValueError("component partition masks must be pairwise disjoint")
        observed.update(points)
        if not _connected(points):
            raise ValueError("partition component must be four-connected")
        first_row, first_column = min(points)
        color = grid.cells[first_row][first_column]
        if _same_color(color, background):
            raise ValueError("background cells cannot belong to a component")
        if any(not _same_color(grid.cells[row][column], color) for row, column in points):
            raise ValueError("partition component must be monochromatic")
        records.append(_Component(mask, points, color))
    if observed != foreground_cells:
        raise ValueError("component partition must cover exactly every foreground cell")

    for record in records:
        same_color = {
            point
            for point in foreground_cells
            if _same_color(grid.cells[point[0]][point[1]], record.color)
        }
        pending = set(same_color)
        seed = min(record.points)
        pending.remove(seed)
        maximal = {seed}
        stack = [seed]
        while stack:
            row, column = stack.pop()
            for delta_row, delta_column in _FOUR:
                neighbor = row + delta_row, column + delta_column
                if neighbor in pending:
                    pending.remove(neighbor)
                    maximal.add(neighbor)
                    stack.append(neighbor)
        if maximal != set(record.points):
            raise ValueError("partition component must be maximal for its exact color")
    return tuple(records)


def _resolve_mask(
    grid: GridValue,
    records: tuple[_Component, ...],
    mask: MaskValue,
    name: str,
) -> _Component:
    _require_mask_compatible(grid, mask, name)
    points = _points(mask)
    matches = [record for record in records if record.points == points]
    if len(matches) != 1:
        raise ValueError(f"{name} must match exactly one partition component")
    return matches[0]


def _resolve_sources(
    grid: GridValue,
    records: tuple[_Component, ...],
    selector: ComponentSelector,
) -> tuple[_Component, ...]:
    if type(selector) is not ComponentSelector:
        raise TypeError("source selector must be one exact ComponentSelector")
    if not selector.components:
        raise ValueError("source selection cannot be empty")
    sources = tuple(
        _resolve_mask(grid, records, mask, f"source selector {index}")
        for index, mask in enumerate(selector.components)
    )
    if len({source.points for source in sources}) != len(sources):
        raise ValueError("source selection cannot contain duplicates")
    return sources


def _line_orientation(points: frozenset[Point], name: str) -> str:
    if len(points) < 2:
        raise ValueError(f"{name} must contain at least two cells")
    rows = {row for row, _ in points}
    columns = {column for _, column in points}
    if len(rows) == 1:
        row = next(iter(rows))
        expected = {(row, column) for column in range(min(columns), max(columns) + 1)}
        orientation = "horizontal"
    elif len(columns) == 1:
        column = next(iter(columns))
        expected = {(row, column) for row in range(min(rows), max(rows) + 1)}
        orientation = "vertical"
    else:
        raise ValueError(f"{name} must be one straight cardinal segment")
    if set(points) != expected:
        raise ValueError(f"{name} must be contiguous")
    return orientation


def _plan_path(source: _Component, target: _Component, target_axis: str) -> frozenset[Point]:
    target_rows = {row for row, _ in target.points}
    target_columns = {column for _, column in target.points}
    source_rows = {row for row, _ in source.points}
    source_columns = {column for _, column in source.points}

    if len(source.points) == 1:
        source_axis = "singleton"
    else:
        source_axis = _line_orientation(source.points, "source")

    if target_axis == "horizontal":
        if source_axis not in {"vertical", "singleton"}:
            raise ValueError("source must be orthogonal to the target")
        column = next(iter(source_columns))
        if column not in target_columns:
            raise ValueError("source axis must intersect the target span")
        target_row = next(iter(target_rows))
        if max(source_rows) < target_row:
            endpoint = (max(source_rows), column)
            direction = (1, 0)
        elif min(source_rows) > target_row:
            endpoint = (min(source_rows), column)
            direction = (-1, 0)
        else:
            raise ValueError("source must lie strictly on one side of the target")
    else:
        if source_axis not in {"horizontal", "singleton"}:
            raise ValueError("source must be orthogonal to the target")
        row = next(iter(source_rows))
        if row not in target_rows:
            raise ValueError("source axis must intersect the target span")
        target_column = next(iter(target_columns))
        if max(source_columns) < target_column:
            endpoint = (row, max(source_columns))
            direction = (0, 1)
        elif min(source_columns) > target_column:
            endpoint = (row, min(source_columns))
            direction = (0, -1)
        else:
            raise ValueError("source must lie strictly on one side of the target")

    path: set[Point] = set()
    cursor = endpoint[0] + direction[0], endpoint[1] + direction[1]
    while cursor not in target.points:
        path.add(cursor)
        cursor = cursor[0] + direction[0], cursor[1] + direction[1]
    if not path:
        raise ValueError("zero-length extension is not permitted")
    return frozenset(path)


def _palette(cells: tuple[tuple[ExactColor, ...], ...]) -> tuple[ExactColor, ...]:
    result = []
    for row in cells:
        for color in row:
            if not any(_same_color(color, known) for known in result):
                result.append(color)
    return tuple(result)


def segment_to_orthogonal_target(
    grid: GridValue,
    partition: ComponentPartition,
    sources: ComponentSelector,
    target: TargetSelector,
    background: ExactColor,
    paint_color_policy: SegmentPaintColorPolicy,
    authority: DevelopmentIdentityAuthority,
) -> GridValue:
    """Extend selected sources toward one orthogonal target from one snapshot."""

    grid = require_grid(grid)
    if type(background) is not ExactColor:
        raise TypeError("background must be one exact ExactColor")
    if background.runtime_revision != grid.runtime_revision:
        raise ValueError("background must share the grid runtime revision")
    if type(paint_color_policy) is not SegmentPaintColorPolicy:
        raise TypeError("paint policy must be one exact SegmentPaintColorPolicy")
    if paint_color_policy is not SegmentPaintColorPolicy.SOURCE_COMPONENT_COLOR:
        raise ValueError("unsupported segment paint-color policy")
    if not callable(getattr(authority, "allocate_subject", None)):
        raise TypeError("authority must provide exact private identity allocation")

    records = _validate_partition(grid, partition, background)
    selected_sources = _resolve_sources(grid, records, sources)
    if type(target) is not TargetSelector:
        raise TypeError("target selector must be one exact TargetSelector")
    selected_target = _resolve_mask(grid, records, target.component, "target selector")
    if any(source.points == selected_target.points for source in selected_sources):
        raise ValueError("source and target selections must be disjoint")
    target_axis = _line_orientation(selected_target.points, "target")

    occupied = frozenset(point for record in records for point in record.points)
    planned: list[tuple[frozenset[Point], ExactColor]] = []
    claimed: set[Point] = set()
    for source in sorted(selected_sources, key=lambda record: min(record.points)):
        path = _plan_path(source, selected_target, target_axis)
        if path & occupied:
            raise ValueError("extension path contains an originally occupied blocker")
        if path & claimed:
            raise ValueError("source extension paths conflict")
        if any(
            row < 0
            or row >= grid.extent.height
            or column < 0
            or column >= grid.extent.width
            for row, column in path
        ):
            raise ValueError("extension path must remain inside the canvas")
        if any(
            not _same_color(grid.cells[row][column], background)
            for row, column in path
        ):
            raise ValueError("extension may paint only original-background cells")
        claimed.update(path)
        planned.append((path, source.color))

    edits = {point: color for path, color in planned for point in path}
    output_cells = tuple(
        tuple(
            edits.get((row, column), grid.cells[row][column])
            for column in range(grid.extent.width)
        )
        for row in range(grid.extent.height)
    )
    input_palette = _palette(grid.cells)
    output_palette = _palette(output_cells)
    if len(input_palette) != len(output_palette) or any(
        not any(_same_color(color, candidate) for candidate in output_palette)
        for color in input_palette
    ):
        raise ValueError("segment extension must preserve the exact palette domain")
    return derived_grid(
        cells=output_cells,
        context=grid.context,
        dependencies=grid.dependencies,
        runtime_revision=grid.runtime_revision,
        authority=authority,
        purpose="segment-to-orthogonal-target",
    )
