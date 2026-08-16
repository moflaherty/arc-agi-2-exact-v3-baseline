"""Relational sparse-edit programs composed from existing region concepts."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class SparseEditProgram:
    strategy: str
    color: int | None = None
    color_b: int | None = None

    @property
    def structural_key(self) -> str:
        suffix = "" if self.color is None else f":color={self.color}"
        if self.color_b is not None:
            suffix += f":color_b={self.color_b}"
        return f"sparse_edit:{self.strategy}{suffix}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "copy_across_uniform_dividers":
            return _copy_across_dividers(grid)
        if self.strategy == "connect_matching_components_diagonally":
            return _connect_matching_components_diagonally(grid)
        if self.strategy == "extend_boundary_anchor_diagonal_ribbon":
            return _extend_boundary_anchor_diagonal_ribbon(grid)
        if self.strategy == "repeat_triangular_position_cycle":
            return _repeat_triangular_position_cycle(grid)
        if self.strategy == "transfer_same_color_frame_glyphs":
            return _transfer_same_color_frame_glyphs(grid)
        if self.strategy == "expand_seed_color_3x3" and self.color is not None:
            return _expand_seed_color_3x3(grid, self.color)
        if self.strategy == "swap_two_colors" and self.color is not None and self.color_b is not None:
            return _swap_two_colors(grid, self.color, self.color_b)
        if self.strategy == "move_leftmost_component_to_touch_nearest":
            return _move_leftmost_component_to_touch_nearest(grid)
        if self.strategy == "move_nonrect_component_to_solid_marker":
            return _move_nonrect_component_to_solid_marker(grid)
        if self.strategy == "swap_colors_within_each_component":
            return _swap_colors_within_each_component(grid)
        if self.strategy == "repeat_anchor_column_suffix":
            return _repeat_anchor_column_suffix(grid)
        if self.strategy == "stagger_aligned_component_pairs":
            return _stagger_aligned_component_pairs(grid)
        raise ValueError("unknown sparse-edit strategy")


def _copy_across_dividers(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    horizontal = [row for row, values in enumerate(grid) if len(set(values)) == 1 and values[0] != background]
    vertical = [column for column in range(len(grid[0])) if len({row[column] for row in grid}) == 1 and grid[0][column] != background]
    if not horizontal and not vertical:
        raise ValueError("requires uniform non-background dividers")
    row_edges = (-1, *horizontal, len(grid))
    column_edges = (-1, *vertical, len(grid[0]))
    row_ranges = [range(a + 1, b) for a, b in zip(row_edges, row_edges[1:])]
    column_ranges = [range(a + 1, b) for a, b in zip(column_edges, column_edges[1:])]
    shapes = {(len(rows), len(columns)) for rows in row_ranges for columns in column_ranges}
    if len(shapes) != 1 or next(iter(shapes)) == (0, 0):
        raise ValueError("dividers must form equal panels")
    panels = [
        (rows, columns, tuple(tuple(grid[row][column] for column in columns) for row in rows))
        for rows in row_ranges
        for columns in column_ranges
    ]
    content = [panel for _, _, panel in panels if any(cell != background for row in panel for cell in row)]
    if len(content) != 1:
        raise ValueError("requires exactly one nonblank source panel")
    source = content[0]
    result = [list(row) for row in grid]
    for rows, columns, _ in panels:
        for source_row, row in enumerate(rows):
            for source_column, column in enumerate(columns):
                result[row][column] = source[source_row][source_column]
    output = tuple(tuple(row) for row in result)
    if output == grid:
        raise ValueError("copy made no change")
    return output


def _components(points: set[tuple[int, int]]) -> list[set[tuple[int, int]]]:
    remaining = set(points)
    result = []
    while remaining:
        component = {remaining.pop()}
        stack = list(component)
        while stack:
            row, column = stack.pop()
            for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if point in remaining:
                    remaining.remove(point)
                    component.add(point)
                    stack.append(point)
        result.append(component)
    return result


def _connect_matching_components_diagonally(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    colors = sorted({cell for row in grid for cell in row} - {background})
    if not colors:
        raise ValueError("requires colored components")
    result = [list(row) for row in grid]
    additions = 0
    for color in colors:
        points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == color}
        components = _components(points)
        if len(components) != 2:
            raise ValueError("each color must occur in exactly two components")
        shapes = []
        for component in components:
            rows = [point[0] for point in component]
            columns = [point[1] for point in component]
            height, width = max(rows) - min(rows) + 1, max(columns) - min(columns) + 1
            if len(component) != height * width:
                raise ValueError("components must be solid rectangles")
            shapes.append((height, width))
        if shapes[0] != shapes[1]:
            raise ValueError("paired components must have equal shape")
        bridges = []
        for start in components[0]:
            for end in components[1]:
                delta_row, delta_column = end[0] - start[0], end[1] - start[1]
                if abs(delta_row) == abs(delta_column) and abs(delta_row) > 1:
                    bridges.append((abs(delta_row), start, end))
        if not bridges:
            raise ValueError("paired components must have a diagonal gap")
        _, start, end = min(bridges)
        row_step = 1 if end[0] > start[0] else -1
        column_step = 1 if end[1] > start[1] else -1
        for offset in range(1, abs(end[0] - start[0])):
            row, column = start[0] + offset * row_step, start[1] + offset * column_step
            if result[row][column] != background:
                raise ValueError("bridge crosses existing content")
            result[row][column] = color
            additions += 1
    if not additions:
        raise ValueError("no bridge additions")
    return tuple(tuple(row) for row in result)


def _extend_boundary_anchor_diagonal_ribbon(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    height, width = len(grid), len(grid[0])
    colored = [(row, column, cell) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell != background]
    boundary = [point for point in colored if point[0] in (0, height - 1)]
    candidates = [point for point in boundary if sum(cell == point[2] for _, _, cell in colored) == 1]
    if len(candidates) != 1:
        raise ValueError("requires one uniquely colored horizontal-boundary anchor")
    anchor_row, anchor_column, color = candidates[0]
    row_step = 1 if anchor_row == 0 else -1
    column_step = 1 if width - 1 - anchor_column >= anchor_column else -1
    result = [list(row) for row in grid]
    additions = 0
    offset = 1
    lateral_shift = 0
    while True:
        row = anchor_row + row_step * offset
        leading = anchor_column + column_step * (offset + lateral_shift)
        trailing = leading - column_step
        if not 0 <= row < height or not (0 <= leading < width or 0 <= trailing < width):
            break
        while any(
            0 <= column < width and result[row][column] not in (background, color)
            for column in (trailing, leading)
        ):
            lateral_shift += 1
            leading += column_step
            trailing += column_step
            if not (0 <= leading < width or 0 <= trailing < width):
                break
        if not (0 <= leading < width or 0 <= trailing < width):
            break
        for column in (trailing, leading):
            if 0 <= column < width and result[row][column] == background:
                result[row][column] = color
                additions += 1
        offset += 1
    if not additions:
        raise ValueError("diagonal ribbon made no additions")
    return tuple(tuple(row) for row in result)


def _repeat_triangular_position_cycle(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    foreground = [(row, column, cell) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell != background]
    rows = {row for row, _, _ in foreground}
    if len(rows) != 1 or len(foreground) < 2:
        raise ValueError("requires a single sparse sequence row")
    row = next(iter(rows))
    seeds = sorted((column, cell) for _, column, cell in foreground)
    if [column for column, _ in seeds] != [index * (index + 1) // 2 for index in range(len(seeds))]:
        raise ValueError("seed positions must begin the triangular sequence")
    colors = [cell for _, cell in seeds]
    result = [list(values) for values in grid]
    index = len(seeds)
    while True:
        column = index * (index + 1) // 2
        if column >= len(grid[0]):
            break
        result[row][column] = colors[index % len(colors)]
        index += 1
    output = tuple(tuple(values) for values in result)
    if output == grid:
        raise ValueError("triangular sequence was already complete")
    return output


def _transfer_same_color_frame_glyphs(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    height, width = len(grid), len(grid[0])
    frames = []
    for top in range(height - 4):
        for left in range(width - 4):
            color = grid[top][left]
            if color == background:
                continue
            border = (
                [(top, column) for column in range(left, left + 5)]
                + [(top + 4, column) for column in range(left, left + 5)]
                + [(row, left) for row in range(top + 1, top + 4)]
                + [(row, left + 4) for row in range(top + 1, top + 4)]
            )
            if all(grid[row][column] == color for row, column in border):
                frames.append((top, left, color))
    # Suppress overlapping detections and require the regular five-cell frames.
    selected = []
    occupied: set[tuple[int, int]] = set()
    for top, left, color in sorted(frames):
        cells = {(row, column) for row in range(top, top + 5) for column in range(left, left + 5)}
        if cells & occupied:
            continue
        selected.append((top, left, color))
        occupied.update(cells)
    if len(selected) < 2:
        raise ValueError("requires multiple framed glyph cells")
    groups: dict[int, list[tuple[int, int, int]]] = {}
    for frame in selected:
        groups.setdefault(frame[2], []).append(frame)
    result = [list(row) for row in grid]
    additions = 0
    for same_color in groups.values():
        if len(same_color) < 2:
            continue
        masks = []
        for top, left, color in same_color:
            masks.append({
                (row - top - 1, column - left - 1)
                for row in range(top + 1, top + 4)
                for column in range(left + 1, left + 4)
                if grid[row][column] == color
            })
        union = set().union(*masks)
        for top, left, color in same_color:
            for row_offset, column_offset in union:
                row, column = top + 1 + row_offset, left + 1 + column_offset
                if result[row][column] == background:
                    result[row][column] = color
                    additions += 1
                elif result[row][column] != color:
                    raise ValueError("glyph transfer would overwrite content")
    if not additions:
        raise ValueError("glyph transfer made no additions")
    return tuple(tuple(row) for row in result)


def _expand_seed_color_3x3(grid: Grid, color: int) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    seeds = [(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == color]
    if not seeds or color == background:
        raise ValueError("requires non-background seeds")
    result = [list(row) for row in grid]
    additions = 0
    for seed_row, seed_column in seeds:
        for row in range(max(0, seed_row - 1), min(len(grid), seed_row + 2)):
            for column in range(max(0, seed_column - 1), min(len(grid[0]), seed_column + 2)):
                if result[row][column] == background:
                    result[row][column] = color
                    additions += 1
    if not additions:
        raise ValueError("seed expansion made no additions")
    return tuple(tuple(row) for row in result)


def _swap_two_colors(grid: Grid, color_a: int, color_b: int) -> Grid:
    if color_a == color_b:
        raise ValueError("swap colors must differ")
    present = {cell for row in grid for cell in row}
    if color_a not in present or color_b not in present:
        raise ValueError("both swap colors must be present")
    return tuple(tuple(color_b if cell == color_a else color_a if cell == color_b else cell for cell in row) for row in grid)


def _move_leftmost_component_to_touch_nearest(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell != background}
    components = _components(points)
    if len(components) != 2:
        raise ValueError("requires exactly two foreground components")
    components.sort(key=lambda component: (min(column for _, column in component), min(row for row, _ in component)))
    moving, target = components
    moving_max = max(column for _, column in moving)
    target_min = min(column for _, column in target)
    if moving_max >= target_min:
        raise ValueError("components must be horizontally separated")
    moving_rows = {row for row, _ in moving}
    target_rows = {row for row, _ in target}
    if not moving_rows & target_rows:
        raise ValueError("components must overlap in row extent")
    shift = target_min - moving_max - 1
    if shift <= 0:
        raise ValueError("components already touch")
    result = [list(row) for row in grid]
    for row, column in moving:
        result[row][column] = background
    for row, column in moving:
        destination = column + shift
        if result[row][destination] != background:
            raise ValueError("translation overlaps content")
        result[row][destination] = grid[row][column]
    return tuple(tuple(row) for row in result)


def _solid_rectangle(component: set[tuple[int, int]]) -> bool:
    rows = [row for row, _ in component]
    columns = [column for _, column in component]
    return len(component) == (max(rows) - min(rows) + 1) * (max(columns) - min(columns) + 1)


def _move_nonrect_component_to_solid_marker(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell != background}
    components = _components(points)
    if len(components) != 2:
        raise ValueError("requires exactly two components")
    solids = [component for component in components if _solid_rectangle(component)]
    nonrects = [component for component in components if not _solid_rectangle(component)]
    if len(solids) != 1 or len(nonrects) != 1:
        raise ValueError("requires one solid marker and one nonrectangular component")
    marker, moving = solids[0], nonrects[0]
    moving_rows, marker_rows = {row for row, _ in moving}, {row for row, _ in marker}
    moving_columns, marker_columns = {column for _, column in moving}, {column for _, column in marker}
    if moving_rows & marker_rows:
        shift_row = 0
        if max(moving_columns) < min(marker_columns):
            shift_column = min(marker_columns) - max(moving_columns) - 1
        elif max(marker_columns) < min(moving_columns):
            shift_column = max(marker_columns) - min(moving_columns) + 1
        else:
            raise ValueError("horizontal extents overlap")
    elif moving_columns & marker_columns:
        shift_column = 0
        if max(moving_rows) < min(marker_rows):
            shift_row = min(marker_rows) - max(moving_rows) - 1
        elif max(marker_rows) < min(moving_rows):
            shift_row = max(marker_rows) - min(moving_rows) + 1
        else:
            raise ValueError("vertical extents overlap")
    else:
        raise ValueError("components require cardinal alignment")
    if shift_row == shift_column == 0:
        raise ValueError("component already touches marker")
    result = [list(row) for row in grid]
    values = {(row, column): grid[row][column] for row, column in moving}
    for row, column in moving:
        result[row][column] = background
    for (row, column), color in values.items():
        destination = row + shift_row, column + shift_column
        if result[destination[0]][destination[1]] != background:
            raise ValueError("translation overlaps content")
        result[destination[0]][destination[1]] = color
    return tuple(tuple(row) for row in result)


def _swap_colors_within_each_component(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell != background}
    components = _components(points)
    if not components:
        raise ValueError("requires foreground components")
    result = [list(row) for row in grid]
    for component in components:
        colors = sorted({grid[row][column] for row, column in component})
        if len(colors) != 2:
            raise ValueError("every component must contain exactly two colors")
        left, right = colors
        for row, column in component:
            result[row][column] = right if grid[row][column] == left else left
    return tuple(tuple(row) for row in result)


def _repeat_anchor_column_suffix(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    height, width = len(grid), len(grid[0])
    candidates = []
    for column in range(width):
        nonblank = [row for row in range(height) if grid[row][column] != background]
        if nonblank and nonblank == list(range(nonblank[-1] + 1)):
            colors = {grid[row][column] for row in nonblank}
            if len(colors) == 1 and all(grid[row][column] == background for row in range(nonblank[-1] + 1, height)):
                candidates.append((column, nonblank[-1]))
    if len(candidates) != 1:
        raise ValueError("requires one top-anchored contiguous guide column")
    column, guide_end = candidates[0]
    block_rows = range(0, guide_end + 1)
    pattern = tuple(
        tuple(grid[row][other] for other in range(column + 1, width))
        for row in block_rows
    )
    if not any(cell != background for row in pattern for cell in row):
        raise ValueError("guide suffix must contain content")
    result = [list(row) for row in grid]
    additions = 0
    output_row = guide_end + 1
    while output_row < height:
        for offset, values in enumerate(pattern):
            if output_row + offset >= height:
                break
            for suffix_column, cell in enumerate(values, start=column + 1):
                if cell != background:
                    if result[output_row + offset][suffix_column] != background:
                        raise ValueError("suffix repetition overlaps content")
                    result[output_row + offset][suffix_column] = cell
                    additions += 1
        output_row += len(pattern)
    if not additions:
        raise ValueError("suffix repetition made no additions")
    return tuple(tuple(row) for row in result)


def _stagger_aligned_component_pairs(grid: Grid) -> Grid:
    background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    components = []
    for color in sorted({cell for row in grid for cell in row} - {background}):
        points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == color}
        components.extend((component, color) for component in _components(points))
    if len(components) < 2 or len(components) % 2:
        raise ValueError("requires an even set of monochrome components")
    remaining = set(range(len(components)))
    shifts: dict[int, tuple[int, int]] = {}
    while remaining:
        first = min(remaining)
        points_a, _ = components[first]
        rows_a, columns_a = {row for row, _ in points_a}, {column for _, column in points_a}
        candidates = []
        for second in remaining - {first}:
            points_b, _ = components[second]
            rows_b, columns_b = {row for row, _ in points_b}, {column for _, column in points_b}
            if columns_a & columns_b and not rows_a & rows_b:
                distance = min(abs(row_a - row_b) for row_a in rows_a for row_b in rows_b)
                candidates.append((distance, second, "VERTICAL"))
            elif rows_a & rows_b and not columns_a & columns_b:
                distance = min(abs(column_a - column_b) for column_a in columns_a for column_b in columns_b)
                candidates.append((distance, second, "HORIZONTAL"))
        if not candidates:
            raise ValueError("components cannot be paired by aligned extent")
        _, second, orientation = min(candidates)
        points_b, _ = components[second]
        if orientation == "VERTICAL":
            upper, lower = (first, second) if min(row for row, _ in points_a) < min(row for row, _ in points_b) else (second, first)
            shifts[upper], shifts[lower] = (0, -1), (0, 1)
        else:
            left, right = (first, second) if min(column for _, column in points_a) < min(column for _, column in points_b) else (second, first)
            shifts[left], shifts[right] = (-1, 0), (1, 0)
        remaining.remove(first)
        remaining.remove(second)
    result = [list(row) for row in grid]
    for points, _ in components:
        for row, column in points:
            result[row][column] = background
    for index, (points, color) in enumerate(components):
        row_shift, column_shift = shifts[index]
        for row, column in points:
            destination = row + row_shift, column + column_shift
            if not 0 <= destination[0] < len(grid) or not 0 <= destination[1] < len(grid[0]):
                raise ValueError("stagger leaves canvas")
            if result[destination[0]][destination[1]] != background:
                raise ValueError("stagger overlaps another component")
            result[destination[0]][destination[1]] = color
    return tuple(tuple(row) for row in result)


def search(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[SparseEditProgram, ...]:
    matches = []
    for strategy in (
        "connect_matching_components_diagonally",
        "copy_across_uniform_dividers",
        "extend_boundary_anchor_diagonal_ribbon",
        "repeat_triangular_position_cycle",
        "transfer_same_color_frame_glyphs",
    ):
        program = SparseEditProgram(strategy)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                matches.append(program)
        except (IndexError, TypeError, ValueError):
            pass
    colors = sorted(set.intersection(*(
        {cell for row in source for cell in row}
        for source, _ in training_pairs
    )))
    for color in colors:
        program = SparseEditProgram("expand_seed_color_3x3", color)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                matches.append(program)
        except (IndexError, TypeError, ValueError):
            pass
    for index, color_a in enumerate(colors):
        for color_b in colors[index + 1 :]:
            program = SparseEditProgram("swap_two_colors", color_a, color_b)
            try:
                if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                    matches.append(program)
            except (IndexError, TypeError, ValueError):
                pass
    program = SparseEditProgram("move_leftmost_component_to_touch_nearest")
    try:
        if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
            matches.append(program)
    except (IndexError, TypeError, ValueError):
        pass
    for strategy in (
        "move_nonrect_component_to_solid_marker",
        "repeat_anchor_column_suffix",
        "stagger_aligned_component_pairs",
        "swap_colors_within_each_component",
    ):
        program = SparseEditProgram(strategy)
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                matches.append(program)
        except (IndexError, TypeError, ValueError):
            pass
    return tuple(matches)
