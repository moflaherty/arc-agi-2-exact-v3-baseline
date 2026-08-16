"""Reusable relational strategy templates over exact integer grids."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from enum import Enum


Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


class Strategy(str, Enum):
    MODAL_REFLECTION_ORBIT_REPAIR = "modal_reflection_orbit_repair"
    NEAREST_PARALLEL_BOUNDARY_RECOLOR = "nearest_parallel_boundary_recolor"
    PROJECT_EXTERNAL_MARKERS_TO_RECTANGLE = "project_external_markers_to_rectangle"
    COMPLETE_REFLECTION_PANEL_BLOCK = "complete_reflection_panel_block"
    MOVE_SPECIAL_MARKER_TOWARD_EXTERNAL = "move_special_marker_toward_external"
    MODAL_CELL_BLOCK_STAMP = "modal_cell_block_stamp"
    MARKED_SEGMENT_CODE_SUBSTITUTION = "marked_segment_code_substitution"
    EQUAL_PANEL_PRIORITY_OVERLAY = "equal_panel_priority_overlay"
    LOCAL_WINDOW_TEMPLATE_COMPLETION = "local_window_template_completion"
    MARKER_DIRECTED_REFLECTION_COMPLETION = "marker_directed_reflection_completion"
    COMPLETE_ONE_CELL_RECTANGLE = "complete_one_cell_rectangle"
    RECOLOR_MULTI_CELL_BACKGROUND_COMPONENTS = "recolor_multi_cell_background_components"
    REFLECT_SELECTED_COMPONENT = "reflect_selected_component"
    MOVE_EDGE_CODED_COMPONENTS = "move_edge_coded_components"
    FILL_BOUNDS_AND_PROJECT_OPENINGS = "fill_bounds_and_project_openings"


@dataclass(frozen=True, slots=True)
class StrategyProgram:
    strategy: Strategy
    selected_color: int | None = None
    marker_color: int | None = None
    codebook: tuple[int, int, int, int] | None = None
    parameters: tuple[int, ...] | None = None

    @property
    def structural_key(self) -> str:
        return f"{self.strategy.value}:{self.selected_color}:{self.marker_color}:{self.codebook}:{self.parameters}"

    @property
    def description_length(self) -> int:
        return 3 + (len(self.codebook) if self.codebook is not None else 0) + (len(self.parameters) if self.parameters is not None else 0)


def _components(grid: Grid, color: int) -> tuple[frozenset[Point], ...]:
    unseen = {(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c] == color}
    result = []
    while unseen:
        seed = min(unseen)
        unseen.remove(seed)
        component = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if point in unseen:
                    unseen.remove(point)
                    component.add(point)
                    queue.append(point)
        result.append(frozenset(component))
    return tuple(result)


def _all_components(grid: Grid, points: set[Point]) -> tuple[frozenset[Point], ...]:
    remaining = set(points)
    result = []
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        component = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if point in remaining:
                    remaining.remove(point)
                    component.add(point)
                    queue.append(point)
        result.append(frozenset(component))
    return tuple(result)


def _separator_slices(grid: Grid) -> tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]:
    rows = tuple(r for r, row in enumerate(grid) if len(set(row)) == 1)
    columns = tuple(c for c in range(len(grid[0])) if len({grid[r][c] for r in range(len(grid))}) == 1)

    def slices(length: int, separators: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
        bounds = (-1, *separators, length)
        return tuple((a + 1, b) for a, b in zip(bounds, bounds[1:]) if a + 1 < b)

    return slices(len(grid), rows), slices(len(grid[0]), columns)


def _modal_orbit_repair(grid: Grid, corruption: int) -> Grid:
    height, width = len(grid), len(grid[0])
    result = [list(row) for row in grid]
    visited: set[frozenset[Point]] = set()
    changed = False
    for row in range(height):
        for column in range(width):
            orbit = frozenset(((row, column), (row, width - 1 - column), (height - 1 - row, column), (height - 1 - row, width - 1 - column)))
            if orbit in visited:
                continue
            visited.add(orbit)
            values = [grid[r][c] for r, c in orbit if grid[r][c] != corruption]
            counts = Counter(values)
            if not counts:
                continue
            ranked = counts.most_common()
            if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
                continue
            winner = ranked[0][0]
            for r, c in orbit:
                if grid[r][c] == corruption:
                    result[r][c] = winner
                    changed = True
    if not changed:
        raise ValueError("no repairable corruption orbit")
    return tuple(tuple(row) for row in result)


def _nearest_boundary_recolor(grid: Grid, marker: int) -> Grid:
    height, width = len(grid), len(grid[0])
    modal = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    full_rows = [(r, grid[r][0]) for r in range(height) if len(set(grid[r])) == 1 and grid[r][0] not in (marker, modal)]
    full_columns = [(c, grid[0][c]) for c in range(width) if len({grid[r][c] for r in range(height)}) == 1 and grid[0][c] not in (marker, modal)]
    if (len(full_rows), len(full_columns)) not in ((2, 0), (0, 2)):
        raise ValueError("requires exactly two parallel uniform lines")
    result = [list(row) for row in grid]
    changed = False
    for row in range(height):
        for column in range(width):
            if grid[row][column] != marker:
                continue
            if full_rows:
                distances = sorted((abs(row - line), color) for line, color in full_rows)
            else:
                distances = sorted((abs(column - line), color) for line, color in full_columns)
            if len(distances) > 1 and distances[0][0] == distances[1][0]:
                raise ValueError("marker is equidistant from boundary lines")
            result[row][column] = distances[0][1]
            changed = True
    if not changed:
        raise ValueError("selected marker color absent")
    return tuple(tuple(row) for row in result)


def _project_to_rectangle(grid: Grid) -> Grid:
    counts = Counter(cell for row in grid for cell in row)
    background = counts.most_common(1)[0][0]
    rectangles = []
    for color in counts:
        if color == background:
            continue
        for component in _components(grid, color):
            rows = [r for r, _ in component]
            columns = [c for _, c in component]
            bounds = {(r, c) for r in range(min(rows), max(rows) + 1) for c in range(min(columns), max(columns) + 1)}
            if bounds == set(component) and len(component) > 1:
                rectangles.append((len(component), color, min(rows), max(rows), min(columns), max(columns)))
    if not rectangles:
        raise ValueError("no solid rectangle")
    _, rectangle_color, top, bottom, left, right = max(rectangles)
    result = [list(row) for row in grid]
    changed = False
    for color in counts:
        if color in (background, rectangle_color):
            continue
        for component in _components(grid, color):
            if len(component) != 1:
                continue
            row, column = next(iter(component))
            if top <= row <= bottom and column < left:
                target = row, left
            elif top <= row <= bottom and column > right:
                target = row, right
            elif left <= column <= right and row < top:
                target = top, column
            elif left <= column <= right and row > bottom:
                target = bottom, column
            else:
                continue
            result[target[0]][target[1]] = color
            changed = True
    if not changed:
        raise ValueError("no orthogonally projectable external markers")
    return tuple(tuple(row) for row in result)


def _complete_panel_block(grid: Grid) -> Grid:
    row_slices, column_slices = _separator_slices(grid)
    if len(row_slices) < 2 or len(column_slices) < 2:
        raise ValueError("requires at least a 2x2 panel layout")
    result = [list(row) for row in grid]
    changed = False
    for top in range(len(row_slices) - 1):
        for left in range(len(column_slices) - 1):
            keys = ((top, left), (top, left + 1), (top + 1, left), (top + 1, left + 1))
            panels = {}
            for panel_row, panel_column in keys:
                r0, r1 = row_slices[panel_row]
                c0, c1 = column_slices[panel_column]
                panels[(panel_row, panel_column)] = tuple(tuple(grid[r][c] for c in range(c0, c1)) for r in range(r0, r1))
            background = Counter(cell for panel in panels.values() for row in panel for cell in row).most_common(1)[0][0]
            missing = [key for key, panel in panels.items() if all(cell == background for row in panel for cell in row)]
            if len(missing) != 1:
                continue
            missing_key = missing[0]
            occupied = [key for key in keys if key != missing_key]
            for anchor_key in occupied:
                anchor = panels[anchor_key]

                def expected(key: tuple[int, int]) -> Grid:
                    value = anchor
                    if key[0] != anchor_key[0]:
                        value = tuple(reversed(value))
                    if key[1] != anchor_key[1]:
                        value = tuple(tuple(reversed(row)) for row in value)
                    return value

                if all(panels[key] == expected(key) for key in occupied):
                    source = expected(missing_key)
                    r0, _ = row_slices[missing_key[0]]
                    c0, _ = column_slices[missing_key[1]]
                    for r, row in enumerate(source):
                        for c, cell in enumerate(row):
                            result[r0 + r][c0 + c] = cell
                    changed = True
                    break
    if not changed:
        raise ValueError("no completable reflection panel block")
    return tuple(tuple(row) for row in result)


def _move_special_marker(grid: Grid, special: int, marker_color: int) -> Grid:
    positions = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c] == special]
    if len(positions) != 1:
        raise ValueError("special marker must be singleton")
    old = positions[0]
    markers = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c] == marker_color]
    if len(markers) != 1 or marker_color == special:
        raise ValueError("external marker color must be a distinct singleton")
    marker = markers[0]
    neighbors = [
        grid[row][column]
        for row, column in ((old[0] - 1, old[1]), (old[0] + 1, old[1]), (old[0], old[1] - 1), (old[0], old[1] + 1))
        if 0 <= row < len(grid) and 0 <= column < len(grid[0]) and grid[row][column] != special
    ]
    if not neighbors:
        raise ValueError("special marker has no local replacement evidence")
    replacement = Counter(neighbors).most_common(1)[0][0]
    component = {old}
    frontier = [old]
    while frontier:
        row, column = frontier.pop()
        for candidate in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
            if candidate in component:
                continue
            candidate_row, candidate_column = candidate
            if not (0 <= candidate_row < len(grid) and 0 <= candidate_column < len(grid[0])):
                continue
            if grid[candidate_row][candidate_column] not in {special, replacement}:
                continue
            component.add(candidate)
            frontier.append(candidate)
    top = min(row for row, _ in component)
    bottom = max(row for row, _ in component)
    left = min(column for _, column in component)
    right = max(column for _, column in component)
    delta_row = 0
    delta_column = 0
    if left <= marker[1] <= right:
        delta_row = (marker[0] > old[0]) - (marker[0] < old[0])
    if top <= marker[0] <= bottom:
        delta_column = (marker[1] > old[1]) - (marker[1] < old[1])
    if delta_row == 0 and delta_column == 0:
        delta_row = (marker[0] > old[0]) - (marker[0] < old[0])
        delta_column = (marker[1] > old[1]) - (marker[1] < old[1])
    result = [list(row) for row in grid]
    result[old[0]][old[1]] = replacement
    result[marker[0]][marker[1]] = special
    result[old[0] + delta_row][old[1] + delta_column] = special
    return tuple(tuple(row) for row in result)


def _block_stamp(grid: Grid) -> Grid:
    height, width = len(grid), len(grid[0])
    modal = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    result = [[0 for _ in range(width * width)] for _ in range(height * height)]
    selected = False
    for block_row in range(height):
        for block_column in range(width):
            if grid[block_row][block_column] != modal:
                continue
            selected = True
            for row in range(height):
                for column in range(width):
                    result[block_row * height + row][block_column * width + column] = grid[row][column]
    if not selected:
        raise ValueError("no modal block cells")
    return tuple(tuple(row) for row in result)


def _marked_segment_substitution(grid: Grid, codebook: tuple[int, int, int, int]) -> Grid:
    counts = Counter(cell for row in grid for cell in row)
    marker = next((color for color, count in counts.items() if count >= 2 and all(
        row in (0, len(grid) - 1) or column in (0, len(grid[0]) - 1)
        for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == color
    )), None)
    if marker is None:
        raise ValueError("no boundary marker color")
    positions = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c] == marker]
    by_row: dict[int, list[int]] = {}
    by_column: dict[int, list[int]] = {}
    for row, column in positions:
        by_row.setdefault(row, []).append(column)
        by_column.setdefault(column, []).append(row)
    segments = []
    for row, columns in by_row.items():
        if len(columns) == 2 and set(columns) == {0, len(grid[0]) - 1}:
            segments.append([(row, c) for c in range(1, len(grid[0]) - 1)])
    for column, rows in by_column.items():
        if len(rows) == 2 and set(rows) == {0, len(grid) - 1}:
            segments.append([(r, column) for r in range(1, len(grid) - 1)])
    if not segments:
        raise ValueError("no opposite-boundary marker pairs")
    result = [list(row) for row in grid]
    changed = False
    first = frozenset(codebook[:2])
    second = frozenset(codebook[2:])
    if len(first) != 2 or len(second) != 2 or first & second:
        raise ValueError("codebook must contain two disjoint color pairs")
    mapping = {
        codebook[0]: codebook[2],
        codebook[1]: codebook[3],
        codebook[2]: codebook[0],
        codebook[3]: codebook[1],
    }
    for segment in segments:
        domain = frozenset(grid[r][c] for r, c in segment)
        if domain not in {first, second}:
            continue
        for row, column in segment:
            result[row][column] = mapping[grid[row][column]]
            changed = True
    if not changed:
        raise ValueError("no exact two-color segment domain")
    return tuple(tuple(row) for row in result)


def _equal_panel_priority_overlay(grid: Grid, priority: tuple[int, ...]) -> Grid:
    height, width = len(grid), len(grid[0])
    if height % 2 or width % 2 or not priority:
        raise ValueError("overlay requires four equal panels and a priority")
    half_height, half_width = height // 2, width // 2
    panels = (
        tuple(row[:half_width] for row in grid[:half_height]),
        tuple(row[half_width:] for row in grid[:half_height]),
        tuple(row[:half_width] for row in grid[half_height:]),
        tuple(row[half_width:] for row in grid[half_height:]),
    )
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    return tuple(
        tuple(
            next((color for color in priority if any(panel[row][column] == color for panel in panels)), background)
            for column in range(half_width)
        )
        for row in range(half_height)
    )


def _local_window_template_completion(
    grid: Grid,
    pattern_color: int,
    blank_color: int,
    center_output: int,
    edge_color: int,
) -> Grid:
    if len(grid) < 3 or len(grid[0]) < 3 or pattern_color == blank_color or center_output == edge_color:
        raise ValueError("local template requires distinct input and output roles")
    result = [list(row) for row in grid]
    claimed: set[Point] = set()
    candidates = []
    for top in range(len(grid) - 2):
        for left in range(len(grid[0]) - 2):
            window = frozenset((top + row, left + column) for row in range(3) for column in range(3))
            values = {grid[row][column] for row, column in window}
            if values <= {pattern_color, blank_color} and pattern_color in values and grid[top + 1][left + 1] == blank_color:
                candidates.append((sum(grid[row][column] == pattern_color for row, column in window), top, left, window))
    changed = False
    for _, top, left, window in sorted(candidates, reverse=True):
        if window & claimed:
            continue
        claimed |= window
        for row, column in window:
            if grid[row][column] == blank_color:
                result[row][column] = center_output if (row, column) == (top + 1, left + 1) else edge_color
                changed = True
    if not changed:
        raise ValueError("no disjoint matching local windows")
    return tuple(tuple(row) for row in result)


def _marker_directed_reflection_completion(
    grid: Grid,
    marker_color: int,
    target_color: int,
    output_background: int,
) -> Grid:
    if len({marker_color, target_color, output_background}) != 3:
        raise ValueError("reflection colors must be distinct")
    marker = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == marker_color}
    if target_color == -1:
        candidates = Counter(cell for row in grid for cell in row if cell not in {0, marker_color})
        if not candidates:
            raise ValueError("no derived target color")
        target_color = candidates.most_common(1)[0][0]
    shape = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == target_color}
    if not marker or not shape:
        raise ValueError("marker and shape must both be present")
    marker_rows = {row for row, _ in marker}
    marker_columns = {column for _, column in marker}
    if len(marker_rows) > len(marker_columns):
        if len(marker_columns) != 1:
            raise ValueError("vertical marker must occupy one column")
        marker_column = next(iter(marker_columns))
        shape_columns = [column for _, column in shape]
        boundary = min(shape_columns) if marker_column < min(shape_columns) else max(shape_columns)
        axis_twice = 2 * boundary + (-1 if marker_column < boundary else 1)
        reflected = {(row, axis_twice - column) for row, column in shape}
    else:
        if len(marker_rows) != 1:
            raise ValueError("horizontal marker must occupy one row")
        marker_row = next(iter(marker_rows))
        shape_rows = [row for row, _ in shape]
        boundary = min(shape_rows) if marker_row < min(shape_rows) else max(shape_rows)
        axis_twice = 2 * boundary + (-1 if marker_row < boundary else 1)
        reflected = {(axis_twice - row, column) for row, column in shape}
    complete = shape | marker | reflected
    if any(not (0 <= row < len(grid) and 0 <= column < len(grid[0])) for row, column in complete):
        raise ValueError("reflected shape leaves grid")
    return tuple(
        tuple(target_color if (row, column) in complete else output_background for column in range(len(grid[0])))
        for row in range(len(grid))
    )


def _complete_one_cell_rectangle(grid: Grid, source_color: int, fill_color: int) -> Grid:
    result = [list(row) for row in grid]
    changed = False
    for component in _components(grid, source_color):
        rows = [row for row, _ in component]
        columns = [column for _, column in component]
        bounds = {(row, column) for row in range(min(rows), max(rows) + 1) for column in range(min(columns), max(columns) + 1)}
        missing = bounds - component
        if len(component) == 3 and len(bounds) == 4 and len(missing) == 1:
            row, column = next(iter(missing))
            result[row][column] = fill_color
            changed = True
    if not changed:
        raise ValueError("no one-cell-missing rectangular component")
    return tuple(tuple(row) for row in result)


def _recolor_multi_cell_background_components(grid: Grid, background: int, output_color: int) -> Grid:
    points = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == background}
    result = [list(row) for row in grid]
    changed = False
    for component in _all_components(grid, points):
        if len(component) <= 1:
            continue
        for row, column in component:
            result[row][column] = output_color
        changed = True
    if not changed:
        raise ValueError("no multi-cell background component")
    return tuple(tuple(row) for row in result)


def _reflect_selected_component(grid: Grid, selected_color: int, axis: int) -> Grid:
    components = _components(grid, selected_color)
    if not components:
        raise ValueError("selected color has no component")
    component = max(components, key=len)
    result = [list(row) for row in grid]
    if axis == 0:
        reflected = {(len(grid) - 1 - row, column) for row, column in component}
    elif axis == 1:
        reflected = {(row, len(grid[0]) - 1 - column) for row, column in component}
    else:
        raise ValueError("axis must be zero or one")
    if reflected <= component:
        raise ValueError("reflection adds no cells")
    for row, column in reflected:
        result[row][column] = selected_color
    return tuple(tuple(row) for row in result)


def _move_edge_coded_components(grid: Grid, vacated_color: int) -> Grid:
    top_color = grid[0][0]
    bottom_color = grid[-1][0]
    if top_color == bottom_color:
        raise ValueError("top and bottom edge codes must differ")
    result = [list(row) for row in grid]
    changed = False
    for color, target_edge, from_top in ((top_color, 1, True), (bottom_color, len(grid) - 2, False)):
        moving = [component for component in _components(grid, color) if not any(row in {0, len(grid) - 1} for row, _ in component)]
        for component in moving:
            for row, column in component:
                result[row][column] = vacated_color
            rows = [row for row, _ in component]
            delta = target_edge - (min(rows) if from_top else max(rows))
            translated = {(row + delta, column) for row, column in component}
            if any(not (0 <= row < len(grid)) for row, _ in translated):
                raise ValueError("translated component leaves grid")
            for row, column in translated:
                result[row][column] = color
            changed = True
    if not changed:
        raise ValueError("no interior edge-coded components")
    return tuple(tuple(row) for row in result)


def _fill_bounds_and_project_openings(grid: Grid, boundary_color: int, fill_color: int) -> Grid:
    result = [list(row) for row in grid]
    changed = False
    for component in _components(grid, boundary_color):
        rows = [row for row, _ in component]
        columns = [column for _, column in component]
        top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
        fill = {(row, column) for row in range(top, bottom + 1) for column in range(left, right + 1) if grid[row][column] != boundary_color}
        openings = [(row, column) for row, column in fill if row in {top, bottom} or column in {left, right}]
        if not fill or not openings:
            continue
        for row, column in fill:
            result[row][column] = fill_color
        for row, column in openings:
            if row == top:
                for target in range(top):
                    result[target][column] = fill_color
            elif row == bottom:
                for target in range(bottom + 1, len(grid)):
                    result[target][column] = fill_color
            elif column == left:
                for target in range(left):
                    result[row][target] = fill_color
            elif column == right:
                for target in range(right + 1, len(grid[0])):
                    result[row][target] = fill_color
        changed = True
    if not changed:
        raise ValueError("no component bounds with boundary openings")
    return tuple(tuple(row) for row in result)


def evaluate_strategy(program: StrategyProgram, grid: Grid) -> Grid:
    if type(program) is not StrategyProgram:
        raise TypeError("program must be one exact StrategyProgram")
    if program.strategy is Strategy.MODAL_REFLECTION_ORBIT_REPAIR:
        if type(program.selected_color) is not int:
            raise ValueError("orbit repair requires selected color")
        return _modal_orbit_repair(grid, program.selected_color)
    if program.strategy is Strategy.NEAREST_PARALLEL_BOUNDARY_RECOLOR:
        if type(program.selected_color) is not int:
            raise ValueError("boundary recolor requires selected color")
        return _nearest_boundary_recolor(grid, program.selected_color)
    if program.strategy is Strategy.PROJECT_EXTERNAL_MARKERS_TO_RECTANGLE:
        return _project_to_rectangle(grid)
    if program.strategy is Strategy.COMPLETE_REFLECTION_PANEL_BLOCK:
        return _complete_panel_block(grid)
    if program.strategy is Strategy.MOVE_SPECIAL_MARKER_TOWARD_EXTERNAL:
        if type(program.selected_color) is not int or type(program.marker_color) is not int:
            raise ValueError("marker movement requires selected and marker colors")
        return _move_special_marker(grid, program.selected_color, program.marker_color)
    if program.strategy is Strategy.MODAL_CELL_BLOCK_STAMP:
        return _block_stamp(grid)
    if program.strategy is Strategy.MARKED_SEGMENT_CODE_SUBSTITUTION:
        if program.codebook is None:
            raise ValueError("segment substitution requires a codebook")
        return _marked_segment_substitution(grid, program.codebook)
    if program.strategy is Strategy.EQUAL_PANEL_PRIORITY_OVERLAY:
        if program.parameters is None:
            raise ValueError("panel overlay requires a priority")
        return _equal_panel_priority_overlay(grid, program.parameters)
    if program.strategy is Strategy.LOCAL_WINDOW_TEMPLATE_COMPLETION:
        if program.parameters is None or len(program.parameters) != 4:
            raise ValueError("local template requires four color roles")
        return _local_window_template_completion(grid, *program.parameters)
    if program.strategy is Strategy.MARKER_DIRECTED_REFLECTION_COMPLETION:
        if program.parameters is None or len(program.parameters) != 3:
            raise ValueError("reflection completion requires three colors")
        return _marker_directed_reflection_completion(grid, *program.parameters)
    if program.strategy is Strategy.COMPLETE_ONE_CELL_RECTANGLE:
        if program.parameters is None or len(program.parameters) != 2:
            raise ValueError("rectangle completion requires source and fill colors")
        return _complete_one_cell_rectangle(grid, *program.parameters)
    if program.strategy is Strategy.RECOLOR_MULTI_CELL_BACKGROUND_COMPONENTS:
        if program.parameters is None or len(program.parameters) != 2:
            raise ValueError("bounded recolor requires background and output colors")
        return _recolor_multi_cell_background_components(grid, *program.parameters)
    if program.strategy is Strategy.REFLECT_SELECTED_COMPONENT:
        if program.parameters is None or len(program.parameters) != 2:
            raise ValueError("component reflection requires color and axis")
        return _reflect_selected_component(grid, *program.parameters)
    if program.strategy is Strategy.MOVE_EDGE_CODED_COMPONENTS:
        if program.parameters is None or len(program.parameters) != 1:
            raise ValueError("edge-coded movement requires vacated color")
        return _move_edge_coded_components(grid, *program.parameters)
    if program.strategy is Strategy.FILL_BOUNDS_AND_PROJECT_OPENINGS:
        if program.parameters is None or len(program.parameters) != 2:
            raise ValueError("bounds projection requires boundary and fill colors")
        return _fill_bounds_and_project_openings(grid, *program.parameters)
    raise ValueError("unsupported strategy")
