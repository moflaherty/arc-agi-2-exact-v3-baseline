"""Finite relational strategies for the Issue #1351 exposed-development sprint."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _background(grid: Grid) -> int:
    if any(0 in row for row in grid):
        return 0
    return Counter(cell for row in grid for cell in row).most_common(1)[0][0]


def _components(grid: Grid) -> tuple[frozenset[Point], ...]:
    background = _background(grid)
    remaining = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    }
    result = []
    while remaining:
        seed = min(remaining)
        color = grid[seed[0]][seed[1]]
        remaining.remove(seed)
        component = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for neighbor in (
                (row - 1, column),
                (row + 1, column),
                (row, column - 1),
                (row, column + 1),
            ):
                if neighbor in remaining and grid[neighbor[0]][neighbor[1]] == color:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _bounds(points: frozenset[Point] | set[Point]) -> tuple[int, int, int, int]:
    return (
        min(row for row, _ in points),
        min(column for _, column in points),
        max(row for row, _ in points),
        max(column for _, column in points),
    )


def _crop(grid: Grid, bounds: tuple[int, int, int, int]) -> Grid:
    top, left, bottom, right = bounds
    return tuple(tuple(grid[row][left : right + 1]) for row in range(top, bottom + 1))


def _unique_asymmetric_stacked_square(grid: Grid) -> Grid:
    width = len(grid[0])
    if len(grid) % width:
        raise ValueError("grid is not a vertical stack of squares")
    blocks = [tuple(grid[top : top + width]) for top in range(0, len(grid), width)]

    def symmetry_count(block: Grid) -> int:
        transpose = tuple(
            tuple(block[row][column] for row in range(width))
            for column in range(width)
        )
        return sum(
            (
                block == tuple(tuple(reversed(row)) for row in block),
                block == tuple(reversed(block)),
                block == transpose,
                block == tuple(tuple(reversed(row)) for row in reversed(transpose)),
            )
        )

    selected = [block for block in blocks if symmetry_count(block) == 0]
    if len(selected) != 1:
        raise ValueError("asymmetric stacked square is not unique")
    return selected[0]


def _invert_foreground_bbox(grid: Grid) -> Grid:
    background = _background(grid)
    points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    }
    crop = _crop(grid, _bounds(points))
    colors = sorted({cell for row in crop for cell in row} - {background})
    if len(colors) != 2:
        raise ValueError("bbox inversion requires two foreground colors")
    left, right = colors
    return tuple(
        tuple(right if cell == left else left if cell == right else cell for cell in row)
        for row in crop
    )


def _fill_between_edge_markers(grid: Grid, separator: int) -> Grid:
    background = _background(grid)
    output = [list(row) for row in grid]
    changed = False
    for row, values in enumerate(grid):
        if values[0] == background or values[-1] == background or values[0] == values[-1]:
            continue
        if any(cell != background for cell in values[1:-1]):
            raise ValueError("marker row interior is not empty")
        middle = len(values) // 2
        for column in range(1, middle):
            output[row][column] = values[0]
        output[row][middle] = separator
        for column in range(middle + 1, len(values) - 1):
            output[row][column] = values[-1]
        changed = True
    if not changed:
        raise ValueError("no opposite edge-marker pair found")
    return tuple(tuple(row) for row in output)


def _left_border_frame_diagonal(grid: Grid, diagonal: int, floor: int) -> Grid:
    border = grid[0][0]
    if any(row[0] != border for row in grid) or any(
        cell != _background(grid) for row in grid for cell in row[1:]
    ):
        raise ValueError("requires a uniform left border and blank canvas")
    output = [list(row) for row in grid]
    for column in range(1, len(grid[0])):
        output[-1][column] = floor
    for row in range(min(len(grid) - 1, len(grid[0]) - 1)):
        output[row][len(grid[0]) - 1 - row] = diagonal
    return tuple(tuple(row) for row in output)


def _expand_cells_to_two_by_two(grid: Grid, first: int, second: int) -> Grid:
    background = _background(grid)
    output = []
    for row in grid:
        top: list[int] = []
        bottom: list[int] = []
        for cell in row:
            if cell == background:
                top.extend((background, background))
                bottom.extend((background, background))
            else:
                top.extend((first, second))
                bottom.extend((second, first))
        output.extend((tuple(top), tuple(bottom)))
    return tuple(output)


def _reflecting_row_cycle(grid: Grid) -> Grid:
    if len(grid) < 2:
        raise ValueError("reflecting row cycle requires at least two rows")
    indices = (
        tuple(range(len(grid)))
        + tuple(range(len(grid) - 2, -1, -1))
        + tuple(range(1, len(grid)))
        + tuple(range(len(grid) - 2, -1, -1))
    )
    return tuple(grid[index] for index in indices)


def _pinwheel_quadrants(grid: Grid) -> Grid:
    if len(grid) != len(grid[0]):
        raise ValueError("pinwheel quadrants require a square seed")
    rotate90 = tuple(tuple(row) for row in zip(*reversed(grid), strict=True))
    rotate180 = tuple(tuple(reversed(row)) for row in reversed(grid))
    rotate270 = tuple(tuple(row) for row in zip(*grid, strict=True))[::-1]
    return tuple(
        tuple(grid[row] + rotate270[row]) for row in range(len(grid))
    ) + tuple(
        tuple(rotate180[row] + rotate90[row]) for row in range(len(grid))
    )


def _fill_outlined_rectangles_by_area_parity(grid: Grid, odd: int, even: int) -> Grid:
    background = _background(grid)
    foreground_colors = sorted({cell for row in grid for cell in row if cell != background})
    if len(foreground_colors) != 1:
        raise ValueError("outlined rectangles require one foreground color")
    outline = foreground_colors[0]
    output = [list(row) for row in grid]
    rectangles = 0
    for component in _components(grid):
        seed = next(iter(component))
        if grid[seed[0]][seed[1]] != outline:
            continue
        top, left, bottom, right = _bounds(component)
        if bottom - top < 2 or right - left < 2:
            continue
        perimeter = {
            (row, column)
            for row in range(top, bottom + 1)
            for column in range(left, right + 1)
            if row in (top, bottom) or column in (left, right)
        }
        if component != perimeter:
            continue
        interior_area = (bottom - top - 1) * (right - left - 1)
        fill = odd if interior_area % 2 else even
        for row in range(top + 1, bottom):
            for column in range(left + 1, right):
                if grid[row][column] != background:
                    raise ValueError("outlined rectangle interior is not empty")
                output[row][column] = fill
        rectangles += 1
    if not rectangles:
        raise ValueError("no outlined rectangles found")
    return tuple(tuple(row) for row in output)


def _expand_singleton_to_nearest_corner(grid: Grid) -> Grid:
    background = _background(grid)
    points = [
        (row, column, cell)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    ]
    if len(points) != 1:
        raise ValueError("nearest-corner expansion requires one foreground cell")
    row, column, color = points[0]
    vertical = 0 if row < len(grid) - 1 - row else len(grid) - 1
    horizontal = 0 if column < len(grid[0]) - 1 - column else len(grid[0]) - 1
    output = [list(values) for values in grid]
    for target_row in range(min(row, vertical), max(row, vertical) + 1):
        for target_column in range(min(column, horizontal), max(column, horizontal) + 1):
            output[target_row][target_column] = color
    return tuple(tuple(values) for values in output)


def _extend_orthogonal_segments_to_crossing(grid: Grid, crossing: int) -> Grid:
    background = _background(grid)
    colors = sorted({cell for values in grid for cell in values if cell != background})
    if len(colors) != 2 or crossing in colors:
        raise ValueError("crossing completion requires two segment colors")
    vertical = [
        color
        for color in colors
        if len(
            {
                column
                for values in grid
                for column, cell in enumerate(values)
                if cell == color
            }
        )
        == 1
        and sum(cell == color for values in grid for cell in values) >= 2
    ]
    horizontal = [
        color
        for color in colors
        if len(
            {
                row
                for row, values in enumerate(grid)
                for cell in values
                if cell == color
            }
        )
        == 1
        and sum(cell == color for values in grid for cell in values) >= 2
    ]
    if len(vertical) != 1 or len(horizontal) != 1 or vertical[0] == horizontal[0]:
        raise ValueError("orthogonal segment roles are not unique")
    vertical_color, horizontal_color = vertical[0], horizontal[0]
    column = next(
        column for values in grid for column, cell in enumerate(values) if cell == vertical_color
    )
    row = next(
        row for row, values in enumerate(grid) for cell in values if cell == horizontal_color
    )
    output = [list(values) for values in grid]
    for target_row in range(len(grid)):
        output[target_row][column] = vertical_color
    for target_column in range(len(grid[0])):
        output[row][target_column] = horizontal_color
    output[row][column] = crossing
    return tuple(tuple(values) for values in output)


def _translate_foreground_left_onto_color(grid: Grid, replacement: int) -> Grid:
    background = _background(grid)
    if replacement == background:
        raise ValueError("replacement must differ from the background")
    points = [
        (row, column, cell)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    ]
    if not points:
        raise ValueError("foreground is required")
    output = [[replacement for _ in values] for values in grid]
    for row, column, cell in points:
        if column > 0:
            output[row][column - 1] = cell
    return tuple(tuple(values) for values in output)


def _rank_nonbackground_colors_by_frequency(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values if cell != background)
    if len(counts) != 4 or len(set(counts.values())) != 4:
        raise ValueError("four uniquely ranked foreground colors are required")
    ranked = [color for color, _ in counts.most_common()]
    return tuple((color,) for color in ranked[1:])


def _rank_all_nonbackground_colors_by_frequency(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values if cell != background)
    if len(counts) < 2 or len(set(counts.values())) != len(counts):
        raise ValueError("uniquely ranked foreground colors are required")
    return tuple((color,) for color, _ in counts.most_common())


def _shift_foreground_down_and_recolor(grid: Grid, replacement: int) -> Grid:
    background = _background(grid)
    if not any(cell != background for row in grid for cell in row):
        raise ValueError("foreground required")
    if any(cell != background for cell in grid[-1]):
        raise ValueError("bottom row must be clear")
    output = [[background for _ in row] for row in grid]
    for row, values in enumerate(grid[:-1]):
        for column, cell in enumerate(values):
            if cell != background:
                output[row + 1][column] = replacement
    return tuple(tuple(row) for row in output)


def _four_way_reflect(grid: Grid) -> Grid:
    rows = tuple(tuple(reversed(row)) + row for row in reversed(grid))
    return rows + tuple(reversed(rows))


def _hollow_solid_rectangles(grid: Grid) -> Grid:
    background = _background(grid)
    output = [list(row) for row in grid]
    for component in _components(grid):
        top, left, bottom, right = _bounds(component)
        area = (bottom - top + 1) * (right - left + 1)
        colors = {grid[row][column] for row, column in component}
        if len(colors) != 1 or len(component) != area or bottom - top < 2 or right - left < 2:
            continue
        for row in range(top + 1, bottom):
            for column in range(left + 1, right):
                output[row][column] = background
    return tuple(tuple(row) for row in output)


def _extract_reflected_panel(grid: Grid) -> Grid:
    background = _background(grid)
    height = len(grid)
    width = len(grid[0])
    matches = []
    for separator in range(1, width - 1):
        if separator != width - separator - 1:
            continue
        if len({grid[row][separator] for row in range(height)}) != 1:
            continue
        left = tuple(tuple(values[:separator]) for values in grid)
        right = tuple(tuple(reversed(values[separator + 1 :])) for values in grid)
        merged = []
        valid = True
        for left_row, right_row in zip(left, right, strict=True):
            row = []
            for left_cell, right_cell in zip(left_row, right_row, strict=True):
                if left_cell != background and right_cell != background and left_cell != right_cell:
                    valid = False
                    break
                row.append(right_cell if left_cell == background else left_cell)
            if not valid:
                break
            merged.append(tuple(row))
        if valid and any(cell != background for row in merged for cell in row):
            matches.append(tuple(merged))
    if len(matches) != 1:
        raise ValueError("a unique reflected panel pair is required")
    return matches[0]


def _complete_least_frequent_reflection_orbit(grid: Grid) -> Grid:
    background = _background(grid)
    foreground = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    }
    if not foreground:
        raise ValueError("foreground is required")
    min_row, min_column, max_row, max_column = _bounds(foreground)
    candidates = []
    center_row_twice = min_row + max_row
    center_column_twice = min_column + max_column
    for color in {grid[row][column] for row, column in foreground}:
        seeds = {
            (row, column)
            for row, column in foreground
            if grid[row][column] == color
        }
        additions = set()
        valid = True
        for row, column in seeds:
            row_delta = 2 * row - center_row_twice
            column_delta = 2 * column - center_column_twice
            for _ in range(4):
                row_twice = center_row_twice + row_delta
                column_twice = center_column_twice + column_delta
                if row_twice % 2 or column_twice % 2:
                    valid = False
                    break
                target_row = row_twice // 2
                target_column = column_twice // 2
                target_color = grid[target_row][target_column]
                if target_color not in (background, color):
                    valid = False
                elif target_color == background:
                    additions.add((target_row, target_column))
                row_delta, column_delta = column_delta, -row_delta
        if valid and additions:
            candidates.append((color, additions))
    if len(candidates) != 1:
        raise ValueError("reflection repair is not unique")
    color, additions = candidates[0]
    output = [list(values) for values in grid]
    for row, column in additions:
        output[row][column] = color
    return tuple(tuple(values) for values in output)


def _decorate_two_by_two_blocks(grid: Grid) -> Grid:
    background = _background(grid)
    components = _components(grid)
    if not components:
        raise ValueError("at least one block is required")
    output = [list(values) for values in grid]
    for component in components:
        min_row, min_column, max_row, max_column = _bounds(component)
        if (
            len(component) != 4
            or max_row - min_row != 1
            or max_column - min_column != 1
            or len({grid[row][column] for row, column in component}) != 1
            or min_row == 0
            or min_column == 0
            or max_row + 1 >= len(grid)
            or max_column + 1 >= len(grid[0])
        ):
            raise ValueError("all foreground components must be interior two-by-two blocks")
        decorations = (
            (min_row - 1, min_column - 1, 1),
            (min_row - 1, max_column + 1, 2),
            (max_row + 1, min_column - 1, 3),
            (max_row + 1, max_column + 1, 4),
        )
        for row, column, color in decorations:
            if output[row][column] != background:
                raise ValueError("block decoration collides with foreground")
            output[row][column] = color
    return tuple(tuple(values) for values in output)


def _project_u_centers_to_bottom(grid: Grid, marker: int) -> Grid:
    background = _background(grid)
    components = _components(grid)
    if not components:
        raise ValueError("at least one U object is required")
    output = [list(values) for values in grid]
    for component in components:
        min_row, min_column, max_row, max_column = _bounds(component)
        expected = {
            (min_row, min_column),
            (min_row, min_column + 1),
            (min_row, min_column + 2),
            (min_row + 1, min_column),
            (min_row + 1, min_column + 2),
        }
        if component != expected or max_row - min_row != 1 or max_column - min_column != 2:
            raise ValueError("all foreground components must be upright U objects")
        target = (len(grid) - 1, min_column + 1)
        if output[target[0]][target[1]] != background:
            raise ValueError("bottom projection collides with foreground")
        output[target[0]][target[1]] = marker
    return tuple(tuple(values) for values in output)


def _connect_typed_points_with_elbow(
    grid: Grid, start_color: int, end_color: int, fill: int
) -> Grid:
    background = _background(grid)
    start = [
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == start_color
    ]
    end = [
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == end_color
    ]
    foreground = sum(cell != background for values in grid for cell in values)
    if len(start) != 1 or len(end) != 1 or foreground != 2:
        raise ValueError("exactly two typed singleton points are required")
    start_row, start_column = start[0]
    end_row, end_column = end[0]
    output = [list(values) for values in grid]
    for column in range(min(start_column, end_column) + 1, max(start_column, end_column)):
        if output[start_row][column] != background:
            raise ValueError("horizontal elbow segment collides")
        output[start_row][column] = fill
    for row in range(min(start_row, end_row) + 1, max(start_row, end_row)):
        if output[row][end_column] != background:
            raise ValueError("vertical elbow segment collides")
        output[row][end_column] = fill
    if output[start_row][end_column] != background:
        raise ValueError("elbow collides")
    output[start_row][end_column] = fill
    return tuple(tuple(values) for values in output)


def _recolor_all(grid: Grid, source: int, target: int) -> Grid:
    if source == target or not any(source in values for values in grid):
        raise ValueError("a distinct present source color is required")
    return tuple(
        tuple(target if cell == source else cell for cell in values) for values in grid
    )


def _continue_diagonal_up_right(grid: Grid) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1:
        raise ValueError("a single foreground color is required")
    color = next(iter(colors))
    points = sorted(
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == color
    )
    if not points or len({row + column for row, column in points}) != 1:
        raise ValueError("foreground must be one up-right diagonal")
    if len({row for row, _ in points}) != len(points):
        raise ValueError("diagonal rows must be unique")
    top_row, top_column = min(points)
    length = len(points) + 1
    targets = [(top_row - step, top_column + step) for step in range(1, length + 1)]
    if any(
        row < 0 or column >= len(grid[0])
        for row, column in targets
    ):
        raise ValueError("continued diagonal would leave the canvas")
    output = [[background for _ in values] for values in grid]
    for row, column in targets:
        output[row][column] = color
    return tuple(tuple(values) for values in output)


def _continue_bottom_pattern_diagonally_up(grid: Grid) -> Grid:
    background = _background(grid)
    bottom = grid[-1]
    counts = Counter(cell for cell in bottom if cell != background)
    if len(counts) != 2:
        raise ValueError("two bottom colors are required")
    upper_colors = {
        cell for values in grid[:-1] for cell in values if cell != background
    }
    candidates = [color for color in counts if color not in upper_colors]
    if len(candidates) != 1:
        raise ValueError("the projecting color is not unique")
    color = candidates[0]
    columns = [column for column, cell in enumerate(bottom) if cell == color]
    left, right = min(columns), max(columns)
    if columns != list(range(left, right + 1)):
        raise ValueError("the projecting bottom color must form one segment")
    output = [list(values) for values in grid]
    step = 1
    row = min(
        row
        for row, values in enumerate(grid[:-1])
        if any(cell != background for cell in values)
    ) - 1
    while row >= 0:
        columns = (left - step, right + step)
        placed = False
        for column in columns:
            if 0 <= column < len(grid[0]):
                if output[row][column] not in (background, color):
                    raise ValueError("diagonal continuation collides")
                output[row][column] = color
                placed = True
        if not placed:
            break
        step += 1
        row -= 1
    return tuple(tuple(values) for values in output)


def _move_singleton_color_to_border(grid: Grid) -> Grid:
    background = _background(grid)
    foreground = [
        (row, column, cell)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell != background
    ]
    if len(foreground) != 1:
        raise ValueError("exactly one singleton is required")
    _, _, color = foreground[0]
    output = [[background for _ in values] for values in grid]
    for row in range(len(grid)):
        for column in range(len(grid[0])):
            if row in (0, len(grid) - 1) or column in (0, len(grid[0]) - 1):
                output[row][column] = color
    return tuple(tuple(values) for values in output)


def _fill_horizontal_gaps(grid: Grid, fill: int) -> Grid:
    background = _background(grid)
    output = [list(values) for values in grid]
    changed = 0
    for row, values in enumerate(grid):
        foreground_columns = [column for column, cell in enumerate(values) if cell != background]
        for left, right in zip(foreground_columns, foreground_columns[1:]):
            if right - left <= 1:
                continue
            for column in range(left + 1, right):
                if output[row][column] != background:
                    raise ValueError("horizontal gap is not empty")
                output[row][column] = fill
                changed += 1
    if not changed:
        raise ValueError("no horizontal gaps exist")
    return tuple(tuple(values) for values in output)


def _tile_mask_with_complement(grid: Grid) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1 or len(grid) != len(grid[0]):
        raise ValueError("a square binary mask is required")
    color = next(iter(colors))
    height = len(grid)
    width = len(grid[0])
    complement = tuple(
        tuple(color if cell == background else background for cell in values)
        for values in grid
    )
    return tuple(
        tuple(
            complement[row % height][column % width]
            if grid[row // height][column // width] == color
            else background
            for column in range(width * width)
        )
        for row in range(height * height)
    )


def _extend_edges_with_zero_corners(grid: Grid) -> Grid:
    background = 0
    if len(grid) < 2 or len(grid[0]) < 2:
        raise ValueError("at least two rows and columns are required")
    output = [(background,) + grid[0] + (background,)]
    output.extend((values[0],) + values + (values[-1],) for values in grid)
    output.append((background,) + grid[-1] + (background,))
    return tuple(output)


def _repeat_rows_to_square(grid: Grid) -> Grid:
    width = len(grid[0])
    if len(grid) >= width:
        raise ValueError("input must be shorter than its target square")
    background = _background(grid)

    def shift(values: tuple[int, ...], amount: int) -> tuple[int, ...]:
        if amount >= 0:
            return (background,) * amount + values[: width - amount]
        return values[-amount:] + (background,) * (-amount)

    periods = []
    for height in range(1, len(grid)):
        for horizontal in range(-width + 1, width):
            if all(
                grid[row] == shift(grid[row - height], horizontal)
                for row in range(height, len(grid))
            ):
                periods.append((height, horizontal))
    if not periods:
        raise ValueError("no repeated row-translation period exists")
    height, horizontal = min(periods, key=lambda item: (item[0], abs(item[1]), item[1]))
    result = list(grid)
    while len(result) < width:
        result.append(shift(result[-height], horizontal))
    return tuple(result)


def _grow_prefix_triangle(grid: Grid) -> Grid:
    if len(grid) != 1 or len(grid[0]) % 2:
        raise ValueError("one even-width row is required")
    background = _background(grid)
    row = grid[0]
    foreground = [column for column, cell in enumerate(row) if cell != background]
    if not foreground or foreground != list(range(len(foreground))):
        raise ValueError("foreground must be a left-aligned prefix")
    color = row[0]
    height = len(row) // 2
    return tuple(
        tuple(color if column < len(foreground) + level else background for column in range(len(row)))
        for level in range(height)
    )


def _propagate_top_row_checkerboard(grid: Grid) -> Grid:
    background = _background(grid)
    if any(cell != background for values in grid[1:] for cell in values):
        raise ValueError("only the top row may contain seeds")
    output = [[background for _ in values] for values in grid]
    for column, color in enumerate(grid[0]):
        if color == background:
            continue
        for row in range(len(grid)):
            for target_column in (column - (row % 2), column + (row % 2)):
                if 0 <= target_column < len(grid[0]):
                    output[row][target_column] = color
    return tuple(tuple(values) for values in output)


def _complete_open_rectangle_bottom(grid: Grid) -> Grid:
    background = _background(grid)
    separator_rows = [
        row
        for row, values in enumerate(grid)
        if len(set(values)) == 1 and values[0] != background
    ]
    if len(separator_rows) != 1:
        raise ValueError("one separator row is required")
    separator = separator_rows[0]
    if separator == len(grid) - 1:
        raise ValueError("space below the separator is required")
    source_rows = grid[:separator]
    colors = [cell for values in source_rows for cell in values if cell != background]
    if not colors:
        raise ValueError("source color is required")
    output_color = Counter(colors).most_common(1)[0][0]
    middle = len(grid[0]) // 2
    output = [list(values) for values in grid]
    output[-1][middle] = output_color
    return tuple(tuple(values) for values in output)


def _fill_frame_quadrants_from_markers(grid: Grid) -> Grid:
    background = _background(grid)
    frame_colors = Counter(cell for values in grid for cell in values if cell != background)
    frame = frame_colors.most_common(1)[0][0]
    frame_points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == frame
    }
    top, left, bottom, right = _bounds(frame_points)
    if (bottom - top, right - left) != (5, 5):
        raise ValueError("a six-by-six frame is required")
    markers = [
        (row, column, cell)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell not in (background, frame)
    ]
    if len(markers) != 2:
        raise ValueError("two exterior markers are required")
    corners = ((top, left), (top, right), (bottom, left), (bottom, right))
    roles: dict[int, int] = {}
    for marker_row, marker_column, color in markers:
        distances = [
            abs(marker_row - corner_row) + abs(marker_column - corner_column)
            for corner_row, corner_column in corners
        ]
        nearest = [index for index, distance in enumerate(distances) if distance == min(distances)]
        if len(nearest) != 1:
            raise ValueError("each marker must have a unique nearest frame corner")
        role = 0 if nearest[0] in (0, 3) else 1
        if role in roles:
            raise ValueError("markers must select opposite checkerboard roles")
        roles[role] = color
    if set(roles) != {0, 1}:
        raise ValueError("both checkerboard roles are required")
    output = [list(values) for values in grid]
    for row in range(top + 1, bottom):
        for column in range(left + 1, right):
            upper = row < (top + bottom + 1) // 2
            left_half = column < (left + right + 1) // 2
            output[row][column] = roles[0] if upper == left_half else roles[1]
    return tuple(tuple(values) for values in output)


def _extract_unique_quadrant(grid: Grid) -> Grid:
    background = _background(grid)
    if len(grid) % 2 == 0 or len(grid[0]) % 2 == 0:
        raise ValueError("odd source dimensions are required")
    center_row = len(grid) // 2
    center_column = len(grid[0]) // 2
    if any(cell != background for cell in grid[center_row]) or any(
        grid[row][center_column] != background for row in range(len(grid))
    ):
        raise ValueError("a background cross separator is required")
    panels = (
        tuple(tuple(values[:center_column]) for values in grid[:center_row]),
        tuple(tuple(values[center_column + 1 :]) for values in grid[:center_row]),
        tuple(tuple(values[:center_column]) for values in grid[center_row + 1 :]),
        tuple(tuple(values[center_column + 1 :]) for values in grid[center_row + 1 :]),
    )
    counts = Counter(panels)
    matches = [panel for panel, count in counts.items() if count == 1]
    if len(matches) != 1:
        raise ValueError("exactly one quadrant must differ from the other three")
    return matches[0]


def _recolor_alternating_diagonal_chains(grid: Grid, replacement: int) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1 or replacement in colors or replacement == background:
        raise ValueError("one foreground and a distinct replacement are required")
    foreground = next(iter(colors))
    remaining = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == foreground
    }
    output = [list(values) for values in grid]
    changed = 0
    while remaining:
        start = min(remaining)
        component = {start}
        frontier = [start]
        while frontier:
            row, column = frontier.pop()
            for neighbor in ((row - 1, column - 1), (row + 1, column + 1)):
                if neighbor in remaining and neighbor not in component:
                    component.add(neighbor)
                    frontier.append(neighbor)
        remaining.difference_update(component)
        ordered = sorted(component)
        if any(
            next_row - row != 1 or next_column - column != 1
            for (row, column), (next_row, next_column) in zip(ordered, ordered[1:])
        ):
            raise ValueError("foreground components must be down-right diagonal chains")
        for row, column in ordered[1::2]:
            output[row][column] = replacement
            changed += 1
    if not changed:
        raise ValueError("no alternating chain member exists")
    return tuple(tuple(values) for values in output)


def _recolor_bottom_half_of_vertical_runs(grid: Grid, replacement: int) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1 or replacement in colors or replacement == background:
        raise ValueError("one foreground and a distinct replacement are required")
    foreground = next(iter(colors))
    output = [list(values) for values in grid]
    changed = 0
    for column in range(len(grid[0])):
        rows = [row for row in range(len(grid)) if grid[row][column] == foreground]
        if not rows:
            continue
        if rows != list(range(rows[0], rows[-1] + 1)) or rows[-1] != len(grid) - 1:
            raise ValueError("foreground must form bottom-anchored vertical runs")
        count = len(rows) // 2
        for row in rows[-count:]:
            output[row][column] = replacement
            changed += 1
    if not changed:
        raise ValueError("no vertical run has a bottom half")
    return tuple(tuple(values) for values in output)


def _fill_reflection_from_left_outline(grid: Grid) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1:
        raise ValueError("one foreground color is required")
    foreground = next(iter(colors))
    points = [
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == foreground
    ]
    axis = max(column for _, column in points)
    output = [[background for _ in values] for values in grid]
    changed = 0
    for row in range(len(grid)):
        columns = [column for point_row, column in points if point_row == row]
        if not columns:
            continue
        if columns != list(range(min(columns), max(columns) + 1)):
            raise ValueError("outline rows must be contiguous")
        left = max(columns)
        for column in range(left + 1, 2 * axis - left + 1):
            if column >= len(grid[0]):
                raise ValueError("reflected fill exceeds the grid")
            output[row][column] = foreground
            changed += 1
    if not changed:
        raise ValueError("outline encloses no reflected fill")
    return tuple(tuple(values) for values in output)


def _extract_unique_most_frequent_color_block(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values if cell != background)
    if not counts:
        raise ValueError("foreground is required")
    maximum = max(counts.values())
    colors = [color for color, count in counts.items() if count == maximum]
    if len(colors) != 1:
        raise ValueError("most frequent foreground color is not unique")
    color = colors[0]
    points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == color
    }
    return _crop(grid, _bounds(points))


def _tile_zero_cells_by_input_mask(grid: Grid) -> Grid:
    height, width = len(grid), len(grid[0])
    output = [[0 for _ in range(width * width)] for _ in range(height * height)]
    colors = {cell for values in grid for cell in values if cell != 0}
    if len(colors) != 1:
        raise ValueError("one nonzero color is required")
    color = next(iter(colors))
    for block_row in range(height):
        for block_column in range(width):
            if grid[block_row][block_column] != 0:
                continue
            for row in range(height):
                for column in range(width):
                    if grid[row][column] == 0:
                        output[block_row * height + row][block_column * width + column] = color
    return tuple(tuple(values) for values in output)


def _tile_cells_by_same_color_mask(grid: Grid) -> Grid:
    height, width = len(grid), len(grid[0])
    output = [[0 for _ in range(width * width)] for _ in range(height * height)]
    for block_row in range(height):
        for block_column in range(width):
            color = grid[block_row][block_column]
            for row in range(height):
                for column in range(width):
                    if grid[row][column] == color:
                        output[block_row * height + row][block_column * width + column] = color
    return tuple(tuple(values) for values in output)


def _replace_marker_block_from_external_quadrants(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values if cell != background)
    block_colors = [color for color, count in counts.items() if count == 4]
    singleton_colors = [color for color, count in counts.items() if count == 1]
    if len(block_colors) != 1 or len(singleton_colors) != 4:
        raise ValueError("one four-cell block and four singleton markers are required")
    block = block_colors[0]
    points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == block
    }
    top, left, bottom, right = _bounds(points)
    if (bottom - top, right - left) != (1, 1) or len(points) != 4:
        raise ValueError("marker block must be two-by-two")
    markers = [
        (row, column, cell)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell in singleton_colors
    ]
    output = [[background for _ in values] for values in grid]
    roles = {}
    for marker_row, marker_column, color in markers:
        vertical = 0 if marker_row < top else 1 if marker_row > bottom else None
        horizontal = 0 if marker_column < left else 1 if marker_column > right else None
        if vertical is None or horizontal is None or (vertical, horizontal) in roles:
            raise ValueError("markers must occupy the four exterior quadrants")
        roles[vertical, horizontal] = color
    if len(roles) != 4:
        raise ValueError("all exterior quadrants are required")
    for row in range(top, bottom + 1):
        for column in range(left, right + 1):
            output[row][column] = roles[row - top, column - left]
    return tuple(tuple(values) for values in output)


def _repeat_rows_to_one_and_a_half_height(grid: Grid, replacement: int) -> Grid:
    if len(grid) % 2 or replacement == _background(grid):
        raise ValueError("an even-height grid and foreground replacement are required")
    background = _background(grid)
    if len({cell for values in grid for cell in values}) != 2:
        raise ValueError("a binary pattern is required")
    periods = [
        period
        for period in range(1, len(grid) + 1)
        if all(grid[row] == grid[row % period] for row in range(len(grid)))
    ]
    period = min(periods)
    height = len(grid) * 3 // 2
    return tuple(
        tuple(replacement if cell != background else background for cell in grid[row % period])
        for row in range(height)
    )


def _tile_with_alternating_horizontal_reflection(grid: Grid, scale: int) -> Grid:
    if scale < 2:
        raise ValueError("scale must expand the input")
    output = []
    for block_row in range(scale):
        source = grid if block_row % 2 == 0 else tuple(tuple(reversed(row)) for row in grid)
        for values in source:
            output.append(tuple(cell for _ in range(scale) for cell in values))
    return tuple(output)


def _draw_reflected_diagonal_ray_to_barrier(grid: Grid, replacement: int) -> Grid:
    background = _background(grid)
    barrier_colors = Counter(cell for values in grid for cell in values if cell != background)
    seeds = [color for color, count in barrier_colors.items() if count in (2, 3)]
    barriers = [color for color, count in barrier_colors.items() if count > len(grid[0])]
    if len(seeds) != 1 or len(barriers) != 1 or replacement in (background, *seeds, *barriers):
        raise ValueError("unique seed, barrier, and replacement roles are required")
    seed = seeds[0]
    points = sorted(
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == seed
    )
    if len(points) not in (2, 3) or any(
        next_row - row != 1 or abs(next_column - column) != 1
        for (row, column), (next_row, next_column) in zip(points, points[1:])
    ):
        raise ValueError("seed must be one diagonal segment")
    directions = []
    dr = points[-1][0] - points[-2][0]
    dc = points[-1][1] - points[-2][1]
    for row, column, ray_dr, ray_dc in (
        (*points[-1], dr, dc),
        (*points[0], -dr, -dc),
    ):
        path = []
        reflected = False
        while True:
            row += ray_dr
            column += ray_dc
            if not (0 <= row < len(grid) and 0 <= column < len(grid[0])):
                break
            cell = grid[row][column]
            if cell == barriers[0]:
                if reflected:
                    break
                horizontal = all(cell == barriers[0] for cell in grid[row])
                vertical = all(values[column] == barriers[0] for values in grid)
                if horizontal == vertical:
                    break
                reflected = True
                row -= ray_dr
                column -= ray_dc
                if horizontal:
                    ray_dr = -ray_dr
                else:
                    ray_dc = -ray_dc
                continue
            if cell != background:
                break
            path.append((row, column))
        if reflected and path:
            directions.append(path)
    if len(directions) != 1:
        raise ValueError("exactly one reflected ray is required")
    output = [list(values) for values in grid]
    for row, column in directions[0]:
        output[row][column] = replacement
    return tuple(tuple(values) for values in output)


def _fill_outlined_rectangles_by_interior_area(
    grid: Grid, singleton_fill: int, small_fill: int, large_fill: int
) -> Grid:
    background = _background(grid)
    output = [list(values) for values in grid]
    changed = 0
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1:
        raise ValueError("one outline color is required")
    color = next(iter(colors))
    rectangles = []
    for top in range(len(grid) - 2):
        for bottom in range(top + 2, len(grid)):
            for left in range(len(grid[0]) - 2):
                for right in range(left + 2, len(grid[0])):
                    border = {
                        (row, column)
                        for row in range(top, bottom + 1)
                        for column in range(left, right + 1)
                        if row in (top, bottom) or column in (left, right)
                    }
                    if all(grid[row][column] == color for row, column in border):
                        rectangles.append((top, left, bottom, right))
    for top, left, bottom, right in rectangles:
        border = {
            (row, column)
            for row in range(top, bottom + 1)
            for column in range(left, right + 1)
            if row in (top, bottom) or column in (left, right)
        }
        area = (bottom - top - 1) * (right - left - 1)
        fill = singleton_fill if area == 1 else small_fill if area == 4 else large_fill
        for row in range(top + 1, bottom):
            for column in range(left + 1, right):
                if grid[row][column] != background:
                    raise ValueError("rectangle interior is not empty")
                output[row][column] = fill
                changed += 1
    if not changed:
        raise ValueError("no outlined rectangle exists")
    return tuple(tuple(values) for values in output)


def _drop_foreground_one_row(grid: Grid) -> Grid:
    background = _background(grid)
    if any(cell != background for cell in grid[-1]):
        raise ValueError("bottom row must be empty")
    return (tuple(background for _ in grid[0]),) + grid[:-1]


def _render_nested_layers_from_line_lengths(grid: Grid) -> Grid:
    components = _components(grid)
    if not components:
        raise ValueError("line components are required")
    lengths = []
    for component in components:
        top, left, bottom, right = _bounds(component)
        if top != bottom and left != right:
            raise ValueError("components must be straight lines")
        color = grid[next(iter(component))[0]][next(iter(component))[1]]
        lengths.append((len(component), color))
    if len({length for length, _ in lengths}) != len(lengths):
        raise ValueError("line lengths must be distinct")
    ranked = [color for _, color in sorted(lengths, reverse=True)]
    size = max(length for length, _ in lengths)
    if len(ranked) != (size + 1) // 2:
        raise ValueError("line lengths do not define every nested layer")
    return tuple(
        tuple(ranked[min(row, column, size - 1 - row, size - 1 - column)] for column in range(size))
        for row in range(size)
    )


def _compress_nested_rectangles_to_unit_layers(grid: Grid) -> Grid:
    counts = Counter(cell for values in grid for cell in values)
    if len(counts) < 2 or len(set(counts.values())) != len(counts):
        raise ValueError("nested color areas must be uniquely ranked")
    colors = [color for color, _ in counts.most_common()]
    innermost = colors[-1]
    points = {
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == innermost
    }
    top, left, bottom, right = _bounds(points)
    center = grid[(top + bottom) // 2][(left + right) // 2]
    layers = colors + ([center] if center != innermost else [])
    size = 2 * len(layers) - 1
    return tuple(
        tuple(
            center
            if row == column == size // 2
            else layers[min(row, column, size - 1 - row, size - 1 - column)]
            for column in range(size)
        )
        for row in range(size)
    )


def _resolve_uniform_line_crossing(grid: Grid) -> Grid:
    background = _background(grid)
    colors = sorted({cell for values in grid for cell in values if cell != background})
    if len(colors) != 2:
        raise ValueError("two line colors are required")
    roles = []
    for color in colors:
        points = [(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == color]
        top, left, bottom, right = _bounds(set(points))
        if bottom - top < right - left:
            roles.append(("horizontal", (top, left, bottom, right), color))
        elif right - left < bottom - top:
            roles.append(("vertical", (top, left, bottom, right), color))
        else:
            raise ValueError("each color must define one elongated line")
    horizontal = [role for role in roles if role[0] == "horizontal"]
    vertical = [role for role in roles if role[0] == "vertical"]
    if len(horizontal) != 1 or len(vertical) != 1:
        raise ValueError("one horizontal and one vertical line are required")
    h_top, h_left, h_bottom, h_right = horizontal[0][1]
    v_top, v_left, v_bottom, v_right = vertical[0][1]
    if h_right < v_left or v_right < h_left or h_bottom < v_top or v_bottom < h_top:
        raise ValueError("line bounds do not cross")
    output = [list(values) for values in grid]
    for row in range(max(h_top, v_top), min(h_bottom, v_bottom) + 1):
        for column in range(max(h_left, v_left), min(h_right, v_right) + 1):
            current = grid[row][column]
            output[row][column] = next(color for color in colors if color != current)
    return tuple(tuple(values) for values in output)


def _reconstruct_missing_periodic_region(grid: Grid) -> Grid:
    background = _background(grid)
    missing = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == background}
    if not missing:
        raise ValueError("a missing region is required")
    top, left, bottom, right = _bounds(missing)
    if missing != {(row, column) for row in range(top, bottom + 1) for column in range(left, right + 1)}:
        raise ValueError("missing cells must form one rectangle")
    matches = []
    for row_period in range(1, len(grid) + 1):
        for column_period in range(1, len(grid[0]) + 1):
            classes: dict[tuple[int, int], set[int]] = {}
            for row, values in enumerate(grid):
                for column, cell in enumerate(values):
                    if cell == background:
                        continue
                    classes.setdefault((row % row_period, column % column_period), set()).add(cell)
            if any(len(values) != 1 for values in classes.values()):
                continue
            if all((row % row_period, column % column_period) in classes for row, column in missing):
                area = row_period * column_period
                matches.append((area, row_period, column_period, classes))
    if not matches:
        raise ValueError("no periodic reconstruction is available")
    _, row_period, column_period, classes = min(matches, key=lambda item: item[:3])
    return tuple(
        tuple(next(iter(classes[row % row_period, column % column_period])) for column in range(left, right + 1))
        for row in range(top, bottom + 1)
    )


def _complement_foreground_with_paired_color(grid: Grid) -> Grid:
    background = _background(grid)
    colors = {cell for values in grid for cell in values if cell != background}
    if len(colors) != 1:
        raise ValueError("one foreground color is required")
    foreground = next(iter(colors))
    pairs = {3: 1, 5: 4, 8: 2}
    if foreground not in pairs:
        raise ValueError("foreground has no governed paired color")
    replacement = pairs[foreground]
    return tuple(
        tuple(background if cell == foreground else replacement for cell in values)
        for values in grid
    )


def _pack_separator_quadrants(grid: Grid) -> Grid:
    background = _background(grid)
    full_rows = [row for row, values in enumerate(grid) if len(set(values)) == 1 and values[0] != background]
    full_columns = [column for column in range(len(grid[0])) if len({grid[row][column] for row in range(len(grid))}) == 1 and grid[0][column] != background]
    if len(full_rows) != 1 or len(full_columns) != 1:
        raise ValueError("one full row and column separator are required")
    split_row, split_column = full_rows[0], full_columns[0]
    panels = (
        tuple(tuple(values[:split_column]) for values in grid[:split_row]),
        tuple(tuple(values[split_column + 1 :]) for values in grid[:split_row]),
        tuple(tuple(values[:split_column]) for values in grid[split_row + 1 :] ),
        tuple(tuple(values[split_column + 1 :]) for values in grid[split_row + 1 :] ),
    )
    crops = []
    for panel in panels:
        points = {(row, column) for row, values in enumerate(panel) for column, cell in enumerate(values) if cell != background}
        if not points:
            raise ValueError("every quadrant requires a foreground object")
        crops.append(_crop(panel, _bounds(points)))
    if len({(len(crop), len(crop[0])) for crop in crops}) != 1:
        raise ValueError("quadrant crops must share dimensions")
    height = len(crops[0])
    return tuple(
        crops[0][row] + crops[1][row] if row < height else crops[2][row - height] + crops[3][row - height]
        for row in range(2 * height)
    )


def _repeat_pattern_by_marker_count(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values if cell != background)
    marker_colors = [color for color, count in counts.items() if all(
        sum(cell == color for cell in values) <= 1 for values in grid
    )]
    if len(marker_colors) != 1:
        raise ValueError("one sparse marker color is required")
    marker = marker_colors[0]
    pattern_colors = [color for color in counts if color != marker]
    if len(pattern_colors) != 1:
        raise ValueError("one pattern color is required")
    pattern = pattern_colors[0]
    points = {(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == pattern}
    top, left, bottom, right = _bounds(points)
    size = max(bottom - top + 1, right - left + 1)
    candidates = []
    for crop_top in range(max(0, bottom - size + 1), min(top, len(grid) - size) + 1):
        for crop_left in range(max(0, right - size + 1), min(left, len(grid[0]) - size) + 1):
            crop = tuple(tuple(grid[row][crop_left : crop_left + size]) for row in range(crop_top, crop_top + size))
            if any(cell == marker for values in crop for cell in values):
                continue
            candidates.append(crop)
    expected_count = len(points)
    candidates = [crop for crop in candidates if sum(cell == pattern for values in crop for cell in values) == expected_count]
    if not candidates:
        raise ValueError("pattern does not have a square crop")
    crop = min(candidates, key=lambda value: tuple(cell for values in value for cell in values))
    crop = tuple(tuple(background if cell == marker else cell for cell in values) for values in crop)
    repeats = counts[marker]
    return tuple(tuple(values * repeats) for values in crop)


def _mark_opposite_endpoint_of_directed_segment(grid: Grid) -> Grid:
    background = _background(grid)
    counts = Counter(cell for values in grid for cell in values)
    singleton_colors = [color for color, count in counts.items() if count == 1 and color != background]
    segment_colors = [color for color, count in counts.items() if count == 4 and color != background]
    if len(singleton_colors) != 1 or len(segment_colors) != 1:
        raise ValueError("one singleton and one four-cell segment are required")
    singleton = singleton_colors[0]
    marker = next(
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == singleton
    )
    segment = sorted(
        (row, column)
        for row, values in enumerate(grid)
        for column, cell in enumerate(values)
        if cell == segment_colors[0]
    )
    dr = segment[-1][0] - segment[-2][0]
    dc = segment[-1][1] - segment[-2][1]
    if any((next_row - row, next_column - column) != (dr, dc) for (row, column), (next_row, next_column) in zip(segment, segment[1:])):
        raise ValueError("segment must be straight and contiguous")
    if marker == (segment[0][0] - dr, segment[0][1] - dc):
        ray_dr, ray_dc = -dr, -dc
    elif marker == (segment[-1][0] + dr, segment[-1][1] + dc):
        ray_dr, ray_dc = dr, dc
    else:
        raise ValueError("singleton must cap one segment endpoint")
    ambient = background
    row, column = marker
    target = None
    while True:
        row += ray_dr
        column += ray_dc
        if not (0 <= row < len(grid) and 0 <= column < len(grid[0])):
            break
        if grid[row][column] != ambient:
            target = (row, column)
            break
    if target is None:
        raise ValueError("directed ray does not meet a boundary")
    output = [list(values) for values in grid]
    output[target[0]][target[1]] = ambient
    return tuple(tuple(values) for values in output)


@dataclass(frozen=True, slots=True)
class ExposedStrategyProgram:
    strategy: str
    parameters: tuple[int, ...] = ()

    @property
    def structural_key(self) -> str:
        suffix = ":" + ",".join(map(str, self.parameters)) if self.parameters else ""
        return f"exposed_strategy:{self.strategy}{suffix}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "unique_asymmetric_stacked_square":
            return _unique_asymmetric_stacked_square(grid)
        if self.strategy == "invert_foreground_bbox":
            return _invert_foreground_bbox(grid)
        if self.strategy == "fill_between_edge_markers":
            return _fill_between_edge_markers(grid, self.parameters[0])
        if self.strategy == "left_border_frame_diagonal":
            return _left_border_frame_diagonal(grid, *self.parameters)
        if self.strategy == "expand_cells_to_two_by_two":
            return _expand_cells_to_two_by_two(grid, *self.parameters)
        if self.strategy == "reflecting_row_cycle":
            return _reflecting_row_cycle(grid)
        if self.strategy == "pinwheel_quadrants":
            return _pinwheel_quadrants(grid)
        if self.strategy == "fill_outlined_rectangles_by_area_parity":
            return _fill_outlined_rectangles_by_area_parity(grid, *self.parameters)
        if self.strategy == "expand_singleton_to_nearest_corner":
            return _expand_singleton_to_nearest_corner(grid)
        if self.strategy == "extend_orthogonal_segments_to_crossing":
            return _extend_orthogonal_segments_to_crossing(grid, self.parameters[0])
        if self.strategy == "translate_foreground_left_onto_color":
            return _translate_foreground_left_onto_color(grid, self.parameters[0])
        if self.strategy == "rank_nonbackground_colors_by_frequency":
            return _rank_nonbackground_colors_by_frequency(grid)
        if self.strategy == "rank_all_nonbackground_colors_by_frequency":
            return _rank_all_nonbackground_colors_by_frequency(grid)
        if self.strategy == "shift_foreground_down_and_recolor":
            return _shift_foreground_down_and_recolor(grid, self.parameters[0])
        if self.strategy == "four_way_reflect":
            return _four_way_reflect(grid)
        if self.strategy == "hollow_solid_rectangles":
            return _hollow_solid_rectangles(grid)
        if self.strategy == "extract_reflected_panel":
            return _extract_reflected_panel(grid)
        if self.strategy == "complete_least_frequent_reflection_orbit":
            return _complete_least_frequent_reflection_orbit(grid)
        if self.strategy == "decorate_two_by_two_blocks":
            return _decorate_two_by_two_blocks(grid)
        if self.strategy == "project_u_centers_to_bottom":
            return _project_u_centers_to_bottom(grid, self.parameters[0])
        if self.strategy == "connect_typed_points_with_elbow":
            return _connect_typed_points_with_elbow(grid, *self.parameters)
        if self.strategy == "recolor_all":
            return _recolor_all(grid, *self.parameters)
        if self.strategy == "continue_diagonal_up_right":
            return _continue_diagonal_up_right(grid)
        if self.strategy == "continue_bottom_pattern_diagonally_up":
            return _continue_bottom_pattern_diagonally_up(grid)
        if self.strategy == "move_singleton_color_to_border":
            return _move_singleton_color_to_border(grid)
        if self.strategy == "fill_horizontal_gaps":
            return _fill_horizontal_gaps(grid, self.parameters[0])
        if self.strategy == "tile_mask_with_complement":
            return _tile_mask_with_complement(grid)
        if self.strategy == "extend_edges_with_zero_corners":
            return _extend_edges_with_zero_corners(grid)
        if self.strategy == "repeat_rows_to_square":
            return _repeat_rows_to_square(grid)
        if self.strategy == "grow_prefix_triangle":
            return _grow_prefix_triangle(grid)
        if self.strategy == "propagate_top_row_checkerboard":
            return _propagate_top_row_checkerboard(grid)
        if self.strategy == "complete_open_rectangle_bottom":
            return _complete_open_rectangle_bottom(grid)
        if self.strategy == "fill_frame_quadrants_from_markers":
            return _fill_frame_quadrants_from_markers(grid)
        if self.strategy == "extract_unique_quadrant":
            return _extract_unique_quadrant(grid)
        if self.strategy == "recolor_alternating_diagonal_chains":
            return _recolor_alternating_diagonal_chains(grid, self.parameters[0])
        if self.strategy == "recolor_bottom_half_of_vertical_runs":
            return _recolor_bottom_half_of_vertical_runs(grid, self.parameters[0])
        if self.strategy == "fill_reflection_from_left_outline":
            return _fill_reflection_from_left_outline(grid)
        if self.strategy == "extract_unique_most_frequent_color_block":
            return _extract_unique_most_frequent_color_block(grid)
        if self.strategy == "tile_zero_cells_by_input_mask":
            return _tile_zero_cells_by_input_mask(grid)
        if self.strategy == "tile_cells_by_same_color_mask":
            return _tile_cells_by_same_color_mask(grid)
        if self.strategy == "replace_marker_block_from_external_quadrants":
            return _replace_marker_block_from_external_quadrants(grid)
        if self.strategy == "repeat_rows_to_one_and_a_half_height":
            return _repeat_rows_to_one_and_a_half_height(grid, self.parameters[0])
        if self.strategy == "tile_with_alternating_horizontal_reflection":
            return _tile_with_alternating_horizontal_reflection(grid, self.parameters[0])
        if self.strategy == "draw_reflected_diagonal_ray_to_barrier":
            return _draw_reflected_diagonal_ray_to_barrier(grid, self.parameters[0])
        if self.strategy == "fill_outlined_rectangles_by_interior_area":
            return _fill_outlined_rectangles_by_interior_area(grid, *self.parameters)
        if self.strategy == "drop_foreground_one_row":
            return _drop_foreground_one_row(grid)
        if self.strategy == "render_nested_layers_from_line_lengths":
            return _render_nested_layers_from_line_lengths(grid)
        if self.strategy == "compress_nested_rectangles_to_unit_layers":
            return _compress_nested_rectangles_to_unit_layers(grid)
        if self.strategy == "resolve_uniform_line_crossing":
            return _resolve_uniform_line_crossing(grid)
        if self.strategy == "reconstruct_missing_periodic_region":
            return _reconstruct_missing_periodic_region(grid)
        if self.strategy == "complement_foreground_with_paired_color":
            return _complement_foreground_with_paired_color(grid)
        if self.strategy == "pack_separator_quadrants":
            return _pack_separator_quadrants(grid)
        if self.strategy == "repeat_pattern_by_marker_count":
            return _repeat_pattern_by_marker_count(grid)
        if self.strategy == "erase_first_obstacle_beyond_directed_segment":
            return _mark_opposite_endpoint_of_directed_segment(grid)
        raise ValueError("unknown exposed strategy")


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[ExposedStrategyProgram, ...]:
    colors = sorted(
        {cell for pair in training_pairs for grid in pair for row in grid for cell in row}
    )
    candidates = [
        ExposedStrategyProgram("unique_asymmetric_stacked_square"),
        ExposedStrategyProgram("invert_foreground_bbox"),
        ExposedStrategyProgram("reflecting_row_cycle"),
        ExposedStrategyProgram("pinwheel_quadrants"),
        ExposedStrategyProgram("expand_singleton_to_nearest_corner"),
        ExposedStrategyProgram("rank_nonbackground_colors_by_frequency"),
        ExposedStrategyProgram("rank_all_nonbackground_colors_by_frequency"),
        ExposedStrategyProgram("four_way_reflect"),
        ExposedStrategyProgram("hollow_solid_rectangles"),
        ExposedStrategyProgram("extract_reflected_panel"),
        ExposedStrategyProgram("complete_least_frequent_reflection_orbit"),
        ExposedStrategyProgram("decorate_two_by_two_blocks"),
        ExposedStrategyProgram("continue_diagonal_up_right"),
        ExposedStrategyProgram("continue_bottom_pattern_diagonally_up"),
        ExposedStrategyProgram("move_singleton_color_to_border"),
        ExposedStrategyProgram("tile_mask_with_complement"),
        ExposedStrategyProgram("extend_edges_with_zero_corners"),
        ExposedStrategyProgram("repeat_rows_to_square"),
        ExposedStrategyProgram("grow_prefix_triangle"),
        ExposedStrategyProgram("propagate_top_row_checkerboard"),
        ExposedStrategyProgram("complete_open_rectangle_bottom"),
        ExposedStrategyProgram("fill_frame_quadrants_from_markers"),
        ExposedStrategyProgram("extract_unique_quadrant"),
        ExposedStrategyProgram("fill_reflection_from_left_outline"),
        ExposedStrategyProgram("extract_unique_most_frequent_color_block"),
        ExposedStrategyProgram("tile_zero_cells_by_input_mask"),
        ExposedStrategyProgram("tile_cells_by_same_color_mask"),
        ExposedStrategyProgram("replace_marker_block_from_external_quadrants"),
        ExposedStrategyProgram("drop_foreground_one_row"),
        ExposedStrategyProgram("render_nested_layers_from_line_lengths"),
        ExposedStrategyProgram("compress_nested_rectangles_to_unit_layers"),
        ExposedStrategyProgram("resolve_uniform_line_crossing"),
        ExposedStrategyProgram("reconstruct_missing_periodic_region"),
        ExposedStrategyProgram("complement_foreground_with_paired_color"),
        ExposedStrategyProgram("pack_separator_quadrants"),
        ExposedStrategyProgram("repeat_pattern_by_marker_count"),
        ExposedStrategyProgram("erase_first_obstacle_beyond_directed_segment"),
        ExposedStrategyProgram("tile_with_alternating_horizontal_reflection", (3,)),
    ]
    candidates.extend(
        ExposedStrategyProgram("shift_foreground_down_and_recolor", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("repeat_rows_to_one_and_a_half_height", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("draw_reflected_diagonal_ray_to_barrier", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("fill_outlined_rectangles_by_interior_area", (one, small, large))
        for one in colors
        for small in colors
        for large in colors
        if len({one, small, large}) == 3
    )
    candidates.extend(
        ExposedStrategyProgram("recolor_alternating_diagonal_chains", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("recolor_bottom_half_of_vertical_runs", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("fill_between_edge_markers", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("extend_orthogonal_segments_to_crossing", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("translate_foreground_left_onto_color", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("project_u_centers_to_bottom", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("fill_horizontal_gaps", (color,))
        for color in colors
    )
    candidates.extend(
        ExposedStrategyProgram("recolor_all", (source, target))
        for source in colors
        for target in colors
        if source != target
    )
    candidates.extend(
        ExposedStrategyProgram(
            "connect_typed_points_with_elbow", (start, end, fill)
        )
        for start in colors
        for end in colors
        for fill in colors
        if len({start, end, fill}) == 3
    )
    candidates.extend(
        ExposedStrategyProgram("expand_cells_to_two_by_two", (first, second))
        for first in colors
        for second in colors
        if first != second
    )
    candidates.extend(
        ExposedStrategyProgram("fill_outlined_rectangles_by_area_parity", (odd, even))
        for odd in colors
        for even in colors
        if odd != even
    )
    candidates.extend(
        ExposedStrategyProgram("left_border_frame_diagonal", (diagonal, floor))
        for diagonal in colors
        for floor in colors
        if diagonal != floor
    )
    exact = []
    for program in candidates:
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                exact.append(program)
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    return tuple(exact)
