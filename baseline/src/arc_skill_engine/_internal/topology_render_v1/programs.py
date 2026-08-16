"""Finite relational render templates discovered from the governed capability atlas."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from itertools import permutations

Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _background(grid: Grid) -> int:
    return (
        0
        if any(0 in row for row in grid)
        else Counter(cell for row in grid for cell in row).most_common(1)[0][0]
    )


def _components(grid: Grid, color: int) -> tuple[frozenset[Point], ...]:
    remaining = {
        (r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell == color
    }
    result = []
    while remaining:
        seed = min(remaining)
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
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _normalized(component: frozenset[Point]) -> frozenset[Point]:
    top = min(row for row, _ in component)
    left = min(column for _, column in component)
    return frozenset((row - top, column - left) for row, column in component)


@dataclass(frozen=True, slots=True)
class RenderProgram:
    strategy: str
    colors: tuple[int, ...] = ()

    @property
    def structural_key(self) -> str:
        suffix = ":" + ",".join(map(str, self.colors)) if self.colors else ""
        return f"topology_render:{self.strategy}{suffix}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        output = [list(row) for row in grid]
        height, width = len(grid), len(grid[0])
        background = _background(grid)

        if self.strategy == "l_exemplar_recolor_match":
            (marker,) = self.colors
            marker_points = {
                (r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell == marker
            }
            corners = [
                (r, c)
                for r, c in marker_points
                if all((rr, c) in marker_points for rr in range(r + 1))
                and all((r, cc) in marker_points for cc in range(c + 1))
            ]
            if len(corners) != 1:
                raise ValueError("requires one top-left L divider")
            corner_row, corner_column = corners[0]
            candidates = [
                (color, component)
                for color in sorted({cell for row in grid for cell in row} - {background, marker})
                for component in _components(grid, color)
            ]
            exemplars = [
                component
                for _, component in candidates
                if max(r for r, _ in component) < corner_row
                and max(c for _, c in component) < corner_column
            ]
            if len(exemplars) != 1:
                raise ValueError("requires one exemplar above-left of divider")
            exemplar = exemplars[0]
            matches = [
                component
                for _, component in candidates
                if component != exemplar and _normalized(component) == _normalized(exemplar)
            ]
            if len(matches) != 1:
                raise ValueError("exemplar match is not unique")
            for row, column in matches[0]:
                output[row][column] = marker

        elif self.strategy == "hollow_square_to_plus":
            source, target = self.colors
            matches = []
            for top in range(height - 2):
                for left in range(width - 2):
                    ring = {
                        (top + r, left + c) for r in range(3) for c in range(3) if (r, c) != (1, 1)
                    }
                    if (
                        all(grid[r][c] == source for r, c in ring)
                        and grid[top + 1][left + 1] != source
                    ):
                        matches.append((top, left, ring))
            if not matches:
                raise ValueError("requires at least one hollow 3x3 square")
            for top, left, ring in matches:
                for row, column in ring:
                    output[row][column] = background
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, 2), (2, 1)):
                    output[top + dr][left + dc] = target

        elif self.strategy == "quarter_turn_at_marker":
            source, marker, history = self.colors
            turns = {(-1, 0): (0, 1), (0, 1): (1, 0), (1, 0): (0, -1), (0, -1): (-1, 0)}
            applied = 0
            for row in range(height):
                for column in range(width):
                    if grid[row][column] != marker:
                        continue
                    for direction, rotated in turns.items():
                        points = []
                        rr, cc = row + direction[0], column + direction[1]
                        while 0 <= rr < height and 0 <= cc < width and grid[rr][cc] == source:
                            points.append((rr, cc))
                            rr, cc = rr + direction[0], cc + direction[1]
                        if not points:
                            continue
                        applied += 1
                        for rr, cc in points:
                            output[rr][cc] = history
                        for offset in range(1, len(points) + 1):
                            rr, cc = row + rotated[0] * offset, column + rotated[1] * offset
                            if not (0 <= rr < height and 0 <= cc < width):
                                raise ValueError("rotated segment leaves canvas")
                            output[rr][cc] = source
            if applied != 1:
                raise ValueError("requires exactly one marker-adjacent source segment")

        elif self.strategy == "empty_rows_and_columns":
            (target,) = self.colors
            empty_rows = {
                r for r, row in enumerate(grid) if all(cell == background for cell in row)
            }
            empty_columns = {
                c for c in range(width) if all(grid[r][c] == background for r in range(height))
            }
            if not empty_rows and not empty_columns:
                raise ValueError("requires an empty row or column")
            for row in empty_rows:
                for column in range(width):
                    output[row][column] = target
            for column in empty_columns:
                for row in range(height):
                    output[row][column] = target

        elif self.strategy == "lower_half_recolor":
            source, target = self.colors
            points = [
                (r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell == source
            ]
            if not points:
                raise ValueError("source color is absent")
            top, bottom = min(r for r, _ in points), max(r for r, _ in points)
            threshold = (top + bottom + 1) // 2
            for row, column in points:
                if row >= threshold:
                    output[row][column] = target
        elif self.strategy == "retain_central_column":
            if width % 2 == 0:
                raise ValueError("requires an odd width")
            center = width // 2
            for row in range(height):
                for column in range(width):
                    if column != center:
                        output[row][column] = background
        elif self.strategy == "carve_both_diagonals":
            if height != width or height % 2 == 0:
                raise ValueError("requires an odd square")
            for index in range(height):
                output[index][index] = background
                output[index][width - index - 1] = background
        elif self.strategy == "recolor_full_columns":
            source, target = self.colors
            matches = [c for c in range(width) if all(grid[r][c] == source for r in range(height))]
            if not matches:
                raise ValueError("requires a full source-color column")
            for column in matches:
                for row in range(height):
                    output[row][column] = target
        elif self.strategy == "extend_regular_line":
            source, target = self.colors
            points = sorted(
                (r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell == source
            )
            if len(points) < 2:
                raise ValueError("requires at least two source points")
            dr, dc = points[1][0] - points[0][0], points[1][1] - points[0][1]
            if (
                not dr
                and not dc
                or any(
                    points[i] != (points[0][0] + dr * i, points[0][1] + dc * i)
                    for i in range(len(points))
                )
            ):
                raise ValueError("source points are not a regular line")
            row, column = points[-1][0] + dr, points[-1][1] + dc
            while 0 <= row < height and 0 <= column < width:
                if grid[row][column] != background:
                    raise ValueError("extension is obstructed")
                output[row][column] = target
                row, column = row + dr, column + dc
        elif self.strategy == "remove_cells_outside_solid_2x2":
            kept = 0
            for row in range(height):
                for column in range(width):
                    color = grid[row][column]
                    if color == background:
                        continue
                    supported = any(
                        0 <= row - dr < height - 1
                        and 0 <= column - dc < width - 1
                        and all(
                            grid[row - dr + rr][column - dc + cc] == color
                            for rr in (0, 1)
                            for cc in (0, 1)
                        )
                        for dr in (0, 1)
                        for dc in (0, 1)
                    )
                    if supported:
                        kept += 1
                    else:
                        output[row][column] = background
            if not kept:
                raise ValueError("requires a solid 2x2 foreground region")
        elif self.strategy == "periodic_column_recolor":
            source, target = self.colors
            for row in range(height):
                for column in range(width):
                    if grid[row][column] == source and column % 3 == 0:
                        output[row][column] = target
        elif self.strategy == "bridge_equal_dominoes":
            source, target = self.colors
            changed = 0
            for row in range(height):
                for column in range(width):
                    if grid[row][column] != background:
                        continue
                    left = column >= 2 and grid[row][column - 1] == grid[row][column - 2] == source
                    right = (
                        column + 2 < width
                        and grid[row][column + 1] == grid[row][column + 2] == source
                    )
                    if left and right:
                        output[row][column] = target
                        changed += 1
            if not changed:
                raise ValueError("requires equal-color dominoes separated by one cell")
        elif self.strategy == "fill_alternating_lattice":
            (target,) = self.colors
            if any(cell != background for row in grid for cell in row):
                raise ValueError("requires a blank canvas")
            for row in range(height):
                for column in range(width):
                    if row % 2 == 0 or column % 2 == 0:
                        output[row][column] = target
        elif self.strategy == "complete_latin_rows_and_columns":
            symbols = sorted({cell for row in grid for cell in row} - {background})
            if height != width or len(symbols) != height:
                raise ValueError("requires a square with one symbol set")
            assignments = 0
            while True:
                progress = False
                for row in range(height):
                    missing = set(symbols) - set(output[row])
                    for column in range(width):
                        if output[row][column] != background:
                            continue
                        options = missing - {output[other][column] for other in range(height)}
                        if len(options) == 1:
                            value = options.pop()
                            output[row][column] = value
                            assignments += 1
                            progress = True
                if not progress:
                    break
            if not assignments or any(background in row for row in output):
                raise ValueError("Latin completion is absent or ambiguous")
        elif self.strategy == "project_nonbackground_to_lower_edge":
            additions = 0
            for row in range(height):
                for column in range(width):
                    color = grid[row][column]
                    if color == background:
                        continue
                    for target_row in range(row + 1, height):
                        if output[target_row][column] == background:
                            output[target_row][column] = color
                            additions += 1
            if not additions:
                raise ValueError("requires a downward projection")
        elif self.strategy == "complete_diagonal_periodic_tiling":
            symbols = sorted({cell for row in grid for cell in row} - {background})
            if len(symbols) < 2:
                raise ValueError("requires multiple foreground symbols")
            phases = []
            for ordering in permutations(symbols):
                if all(
                    cell == background or cell == ordering[(row + column) % len(ordering)]
                    for row, values in enumerate(grid)
                    for column, cell in enumerate(values)
                ):
                    phases.append(ordering)
            if len(phases) != 1:
                raise ValueError("diagonal period is not uniquely identified")
            ordering = phases[0]
            for row in range(height):
                for column in range(width):
                    output[row][column] = ordering[(row + column) % len(ordering)]
        elif self.strategy == "extend_singleton_away_from_nearest_edge":
            source, target = self.colors
            markers = [
                (row, column)
                for row, values in enumerate(grid)
                for column, cell in enumerate(values)
                if cell == source
            ]
            if len(markers) != 1:
                raise ValueError("requires one source marker")
            row, column = markers[0]
            edges = [(row, (1, 0)), (height - 1 - row, (-1, 0)), (column, (0, 1)), (width - 1 - column, (0, -1))]
            nearest = min(distance for distance, _ in edges)
            directions = [direction for distance, direction in edges if distance == nearest]
            if len(directions) != 1:
                raise ValueError("nearest marker edge must be unique")
            dr, dc = directions[0]
            changed = 0
            row, column = row + dr, column + dc
            while 0 <= row < height and 0 <= column < width:
                if output[row][column] == background:
                    output[row][column] = target
                    changed += 1
                row, column = row + dr, column + dc
            if not changed:
                raise ValueError("extension made no additions")
        elif self.strategy == "invert_binary_then_tile_2x2":
            colors = sorted({cell for row in grid for cell in row})
            if len(colors) != 2 or height != width:
                raise ValueError("requires a square binary grid")
            first, second = colors
            inverted = tuple(
                tuple(second if cell == first else first for cell in row)
                for row in grid
            )
            output = [list((*row, *row)) for row in inverted]
            output.extend([list(row) for row in output])
        elif self.strategy == "diagonal_pad_rows":
            (padding,) = self.colors
            output = [
                [padding] * (height - row - 1) + list(values) + [padding] * row
                for row, values in enumerate(grid)
            ]
        elif self.strategy == "append_binary_complement":
            foreground, complement = self.colors
            background = _background(grid)
            colors = {cell for row in grid for cell in row}
            if colors != {background, foreground} or complement in colors:
                raise ValueError("requires binary input and a new complement color")
            output = [
                [*values, *(complement if cell == background else background for cell in values)]
                for values in grid
            ]
            if any(cell not in (background, foreground) for row in grid for cell in row):
                raise ValueError("requires binary input")
        elif self.strategy == "append_or_prepend_horizontal_complement":
            foreground, complement = self.colors
            background = _background(grid)
            colors = {cell for row in grid for cell in row}
            if colors != {background, foreground} or complement in colors:
                raise ValueError("requires binary input and a new complement color")
            active = [(row, column) for row, values in enumerate(grid) for column, cell in enumerate(values) if cell == foreground]
            if not active:
                raise ValueError("requires foreground")
            mean_column = sum(column for _, column in active) / len(active)
            transformed = [
                [complement if cell == background else background for cell in values]
                for values in grid
            ]
            if mean_column < (width - 1) / 2:
                output = [[*reversed(other), *values] for values, other in zip(grid, transformed)]
            elif mean_column > (width - 1) / 2:
                output = [[*values, *reversed(other)] for values, other in zip(grid, transformed)]
            else:
                raise ValueError("foreground horizontal side is ambiguous")
        elif self.strategy == "mirror_upper_left_across_cross":
            uniform_rows = [row for row, values in enumerate(grid) if len(set(values)) == 1]
            uniform_columns = [
                column
                for column in range(width)
                if len({grid[row][column] for row in range(height)}) == 1
            ]
            if len(uniform_rows) != 1 or len(uniform_columns) != 1:
                raise ValueError("requires one uniform cross divider")
            divider_row, divider_column = uniform_rows[0], uniform_columns[0]
            marker = grid[divider_row][divider_column]
            if divider_row * 2 + 1 != height or divider_column * 2 + 1 != width:
                raise ValueError("divider must be central")
            panel = tuple(
                tuple(marker if cell != background else background for cell in values[:divider_column])
                for values in grid[:divider_row]
            )
            top = tuple((*row, *reversed(row)) for row in panel)
            output = [list(row) for row in (*top, *reversed(top))]
        elif self.strategy == "recolor_components_with_holes":
            source, target = self.colors
            changed = 0
            for component in _components(grid, source):
                rows = [row for row, _ in component]
                columns = [column for _, column in component]
                top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
                candidates = {
                    (row, column)
                    for row in range(top, bottom + 1)
                    for column in range(left, right + 1)
                    if (row, column) not in component
                }
                exterior = {
                    point
                    for point in candidates
                    if point[0] in (top, bottom) or point[1] in (left, right)
                }
                queue = deque(exterior)
                while queue:
                    row, column = queue.popleft()
                    for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                        if point in candidates and point not in exterior:
                            exterior.add(point)
                            queue.append(point)
                if candidates - exterior:
                    for row, column in component:
                        output[row][column] = target
                        changed += 1
            if not changed:
                raise ValueError("requires a component enclosing a hole")
        elif self.strategy.startswith("recolor_source_adjacent_to_reference_"):
            source, reference, target = self.colors
            diagonal = self.strategy.endswith("eight")
            offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
            if diagonal:
                offsets = (*offsets, (-1, -1), (-1, 1), (1, -1), (1, 1))
            changed = 0
            for row in range(height):
                for column in range(width):
                    if grid[row][column] != source:
                        continue
                    if any(
                        0 <= row + dr < height
                        and 0 <= column + dc < width
                        and grid[row + dr][column + dc] == reference
                        for dr, dc in offsets
                    ):
                        output[row][column] = target
                        changed += 1
            if not changed:
                raise ValueError("requires a source/reference interface")
        else:
            raise ValueError("unknown render strategy")
        return tuple(tuple(row) for row in output)


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[RenderProgram, ...]:
    colors = sorted(
        {
            cell
            for source, target in training_pairs
            for grid in (source, target)
            for row in grid
            for cell in row
        }
    )
    candidates = [RenderProgram("l_exemplar_recolor_match", (marker,)) for marker in colors]
    candidates.extend(
        RenderProgram(strategy)
        for strategy in (
            "retain_central_column",
            "carve_both_diagonals",
            "remove_cells_outside_solid_2x2",
            "complete_latin_rows_and_columns",
            "project_nonbackground_to_lower_edge",
            "complete_diagonal_periodic_tiling",
            "invert_binary_then_tile_2x2",
            "mirror_upper_left_across_cross",
        )
    )
    candidates.extend(RenderProgram("empty_rows_and_columns", (target,)) for target in colors)
    candidates.extend(RenderProgram("fill_alternating_lattice", (target,)) for target in colors)
    candidates.extend(RenderProgram("diagonal_pad_rows", (target,)) for target in colors)
    for foreground in colors:
        for complement in colors:
            if foreground != complement:
                candidates.append(RenderProgram("append_binary_complement", (foreground, complement)))
                candidates.append(RenderProgram("append_or_prepend_horizontal_complement", (foreground, complement)))
    for source in colors:
        for target in colors:
            if source == target:
                continue
            candidates.append(RenderProgram("hollow_square_to_plus", (source, target)))
            candidates.append(RenderProgram("lower_half_recolor", (source, target)))
            candidates.append(RenderProgram("recolor_full_columns", (source, target)))
            candidates.append(RenderProgram("extend_regular_line", (source, target)))
            candidates.append(RenderProgram("periodic_column_recolor", (source, target)))
            candidates.append(RenderProgram("bridge_equal_dominoes", (source, target)))
            candidates.append(RenderProgram("extend_singleton_away_from_nearest_edge", (source, target)))
            candidates.append(RenderProgram("recolor_components_with_holes", (source, target)))
            for marker in colors:
                if marker not in (source, target):
                    candidates.append(
                        RenderProgram("quarter_turn_at_marker", (source, marker, target))
                    )
                    candidates.append(
                        RenderProgram("recolor_source_adjacent_to_reference_four", (source, marker, target))
                    )
                    candidates.append(
                        RenderProgram("recolor_source_adjacent_to_reference_eight", (source, marker, target))
                    )
    candidates.extend(
        RenderProgram("extend_singleton_away_from_nearest_edge", (color, color))
        for color in colors
    )
    exact = []
    for program in candidates:
        try:
            if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
                exact.append(program)
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    return tuple(exact)
