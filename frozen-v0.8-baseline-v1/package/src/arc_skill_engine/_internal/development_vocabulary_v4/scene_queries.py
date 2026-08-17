"""Strict private scene queries approved by Issue #1456 OPTION_1."""

from __future__ import annotations

from collections import deque

from arc_skill_engine._internal.development_vocabulary_v1 import DevelopmentIdentityAuthority
from arc_skill_engine._internal.development_vocabulary_v1._construction import mask_from_cells
from arc_skill_engine.runtime.values import ExactColor, GridValue, MaskValue

from ._support import color_matches, points, require_compatible, require_exact_color_revision
from .model import ColoredMask, Connectivity, MulticolorObject, PathOrientation, Side


_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))
_EIGHT = _FOUR + ((-1, -1), (-1, 1), (1, -1), (1, 1))
_OPPOSITE_PAIRS = (
    ((-1, 0), (1, 0)),
    ((0, -1), (0, 1)),
    ((-1, -1), (1, 1)),
    ((-1, 1), (1, -1)),
)


def region_on_directed_side(
    canvas: GridValue,
    reference: MaskValue,
    orientation: PathOrientation,
    side: Side,
    authority: DevelopmentIdentityAuthority,
) -> MaskValue:
    """Return the strict selected side of a one-cell-wide monotone digital path."""

    require_compatible(canvas, reference, "reference")
    if type(orientation) is not PathOrientation:
        raise TypeError("path orientation must be one exact PathOrientation")
    if type(side) is not Side:
        raise TypeError("path side must be one exact Side")
    selected = points(reference)
    if not selected:
        raise ValueError("directed side requires a nonempty reference path")
    horizontal = orientation in (PathOrientation.LEFT, PathOrientation.RIGHT)
    primary = [column if horizontal else row for row, column in selected]
    low, high = min(primary), max(primary)
    if set(primary) != set(range(low, high + 1)) or len(primary) != high - low + 1:
        raise ValueError("reference must be one-cell-wide and contiguous on its orientation axis")
    by_primary = {
        (column if horizontal else row): (row if horizontal else column)
        for row, column in selected
    }
    values = [by_primary[index] for index in range(low, high + 1)]
    if any(abs(left - right) > 1 for left, right in zip(values, values[1:], strict=False)):
        raise ValueError("reference must be one simple eight-connected monotone path")
    result: set[tuple[int, int]] = set()
    for index in range(low, high + 1):
        normal = by_primary[index]
        if horizontal:
            choose_lower = (
                orientation is PathOrientation.RIGHT and side is Side.LEFT
            ) or (orientation is PathOrientation.LEFT and side is Side.RIGHT)
            rows = range(0, normal) if choose_lower else range(normal + 1, canvas.extent.height)
            result.update((row, index) for row in rows)
        else:
            choose_lower = (
                orientation is PathOrientation.UP and side is Side.LEFT
            ) or (orientation is PathOrientation.DOWN and side is Side.RIGHT)
            columns = (
                range(0, normal) if choose_lower else range(normal + 1, canvas.extent.width)
            )
            result.update((index, column) for column in columns)
    cells = tuple(
        tuple((row, column) in result for column in range(canvas.extent.width))
        for row in range(canvas.extent.height)
    )
    return mask_from_cells(canvas, cells, authority, "region-on-directed-side")


def multicolor_object_partition(
    grid: GridValue,
    background: ExactColor,
    connectivity: Connectivity,
    authority: DevelopmentIdentityAuthority,
) -> tuple[MulticolorObject, ...]:
    """Partition non-background spatial components while retaining exact colors."""

    require_exact_color_revision(background, grid.runtime_revision, "background")
    if type(connectivity) is not Connectivity:
        raise TypeError("connectivity must be one exact Connectivity")
    offsets = _FOUR if connectivity is Connectivity.FOUR else _EIGHT
    remaining = {
        (row, column)
        for row in range(grid.extent.height)
        for column in range(grid.extent.width)
        if not color_matches(grid.cells[row][column], background)
    }
    objects = []
    while remaining:
        start = min(remaining)
        remaining.remove(start)
        queue = deque([start])
        component = []
        while queue:
            row, column = queue.popleft()
            component.append((row, column))
            for delta_row, delta_column in offsets:
                neighbor = row + delta_row, column + delta_column
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
        component.sort()
        selected = set(component)
        cells = tuple(
            tuple((row, column) in selected for column in range(grid.extent.width))
            for row in range(grid.extent.height)
        )
        object_mask = mask_from_cells(grid, cells, authority, "multicolor-object-partition")
        rows = [row for row, _ in component]
        columns = [column for _, column in component]
        objects.append(
            MulticolorObject(
                mask=object_mask,
                color_cells=tuple(
                    (row, column, grid.cells[row][column]) for row, column in component
                ),
                cardinality=len(component),
                bounds=(min(rows), max(rows) + 1, min(columns), max(columns) + 1),
            )
        )
    return tuple(objects)


def hollow_component_interior(
    grid: GridValue,
    component: MaskValue,
    connectivity: Connectivity,
    authority: DevelopmentIdentityAuthority,
) -> MaskValue:
    """Return complement cells enclosed by a component under explicit connectivity."""

    require_compatible(grid, component, "component")
    if type(connectivity) is not Connectivity:
        raise TypeError("connectivity must be one exact Connectivity")
    if not points(component):
        raise ValueError("hollow interior requires a nonempty component")
    offsets = _FOUR if connectivity is Connectivity.FOUR else _EIGHT
    exterior: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int]] = deque()
    for row in range(grid.extent.height):
        for column in (0, grid.extent.width - 1):
            if not component.cells[row][column] and (row, column) not in exterior:
                exterior.add((row, column))
                queue.append((row, column))
    for column in range(grid.extent.width):
        for row in (0, grid.extent.height - 1):
            if not component.cells[row][column] and (row, column) not in exterior:
                exterior.add((row, column))
                queue.append((row, column))
    while queue:
        row, column = queue.popleft()
        for delta_row, delta_column in offsets:
            neighbor = row + delta_row, column + delta_column
            if (
                0 <= neighbor[0] < grid.extent.height
                and 0 <= neighbor[1] < grid.extent.width
                and not component.cells[neighbor[0]][neighbor[1]]
                and neighbor not in exterior
            ):
                exterior.add(neighbor)
                queue.append(neighbor)
    cells = tuple(
        tuple(
            not component.cells[row][column] and (row, column) not in exterior
            for column in range(grid.extent.width)
        )
        for row in range(grid.extent.height)
    )
    return mask_from_cells(grid, cells, authority, "hollow-component-interior")


def _has_continuation(
    grid: GridValue, layer: ColoredMask, row: int, column: int
) -> bool:
    for left, right in _OPPOSITE_PAIRS:
        points_to_check = (
            (row + left[0], column + left[1]),
            (row + right[0], column + right[1]),
        )
        if all(
            0 <= candidate_row < grid.extent.height
            and 0 <= candidate_column < grid.extent.width
            and layer.mask.cells[candidate_row][candidate_column]
            and color_matches(grid.cells[candidate_row][candidate_column], layer.color)
            for candidate_row, candidate_column in points_to_check
        ):
            return True
    return False


def occlusion_layer_order(
    grid: GridValue,
    layers: tuple[ColoredMask, ...],
    crossings: tuple[tuple[int, int], ...],
) -> tuple[tuple[int, int], ...]:
    """Infer the acyclic transitive above/below order supported at exact crossings."""

    if type(layers) is not tuple or len(layers) < 2:
        raise ValueError("occlusion order requires at least two exact layers")
    if any(type(layer) is not ColoredMask for layer in layers):
        raise TypeError("occlusion layers must be exact ColoredMask values")
    for layer in layers:
        require_compatible(grid, layer.mask, "layer mask")
        require_exact_color_revision(layer.color, grid.runtime_revision, "layer color")
    if type(crossings) is not tuple or not crossings:
        raise ValueError("occlusion order requires a nonempty exact crossing tuple")
    if len(set(crossings)) != len(crossings):
        raise ValueError("occlusion crossings must be unique")
    for crossing in crossings:
        if (
            type(crossing) is not tuple
            or len(crossing) != 2
            or any(type(value) is not int for value in crossing)
        ):
            raise TypeError("crossings must be exact integer coordinate pairs")
        if not (0 <= crossing[0] < grid.extent.height and 0 <= crossing[1] < grid.extent.width):
            raise ValueError("crossing is outside the exact grid")
    overlap_cells = {
        (row, column)
        for row in range(grid.extent.height)
        for column in range(grid.extent.width)
        if sum(layer.mask.cells[row][column] for layer in layers) > 1
    }
    if overlap_cells != set(crossings):
        raise ValueError("crossings must exactly enumerate every layer overlap")
    edges: set[tuple[int, int]] = set()
    for row, column in crossings:
        covering = [index for index, layer in enumerate(layers) if layer.mask.cells[row][column]]
        visible = [
            index
            for index in covering
            if color_matches(grid.cells[row][column], layers[index].color)
        ]
        if len(visible) != 1:
            raise ValueError("crossing must have one uniquely visible covering layer")
        above = visible[0]
        for below in covering:
            if below == above:
                continue
            if not _has_continuation(grid, layers[below], row, column):
                raise ValueError("hidden layer lacks local continuation evidence")
            edges.add((above, below))
    if not edges:
        raise ValueError("crossings establish no layer-order evidence")
    closure = set(edges)
    changed = True
    while changed:
        changed = False
        for left, middle in tuple(closure):
            for candidate_middle, right in tuple(closure):
                if middle == candidate_middle and (left, right) not in closure:
                    closure.add((left, right))
                    changed = True
    if any(left == right for left, right in closure):
        raise ValueError("occlusion evidence contains a cycle")
    return tuple(sorted(closure))
