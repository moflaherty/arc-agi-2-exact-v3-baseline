"""Infer a center/background-relative recoloring rule from training deltas."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class LocalRewriteProgram:
    output_color: int | None = None
    strategy: str = "recolor_nonbackground"

    @property
    def structural_key(self) -> str:
        suffix = "" if self.output_color is None else f":constant={self.output_color}"
        return f"local_rewrite:{self.strategy}{suffix}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "delete_unique_nonbackground_count":
            background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
            counts = Counter(cell for row in grid for cell in row if cell != background)
            frequencies = Counter(counts.values())
            selected = [color for color, count in counts.items() if frequencies[count] == 1]
            if len(selected) != 1:
                raise ValueError("requires one color with a unique frequency")
            color = selected[0]
            return tuple(
                tuple(background if cell == color else cell for cell in row)
                for row in grid
            )
        if self.strategy == "swap_interior_colors_within_uniform_border":
            border = Counter(
                (*grid[0], *grid[-1], *(row[0] for row in grid[1:-1]), *(row[-1] for row in grid[1:-1]))
            ).most_common(1)[0][0]
            colors = sorted({cell for row in grid[1:-1] for cell in row[1:-1]} - {border})
            if len(colors) != 2:
                raise ValueError("requires exactly two interior colors")
            first, second = colors
            return tuple(
                tuple(second if cell == first else first if cell == second else cell for cell in row)
                for row in grid
            )
        if self.strategy == "recolor_nonbackground_isolated_from_border" and self.output_color is not None:
            background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
            border_points = {
                (row, column)
                for row in range(len(grid))
                for column in range(len(grid[0]))
                if row in (0, len(grid) - 1) or column in (0, len(grid[0]) - 1)
            }
            connected = {point for point in border_points if grid[point[0]][point[1]] != background}
            stack = list(connected)
            while stack:
                row, column = stack.pop()
                for point in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                    if (
                        0 <= point[0] < len(grid)
                        and 0 <= point[1] < len(grid[0])
                        and point not in connected
                        and grid[point[0]][point[1]] != background
                    ):
                        connected.add(point)
                        stack.append(point)
            return tuple(
                tuple(
                    self.output_color
                    if cell != background and (row, column) not in connected
                    else cell
                    for column, cell in enumerate(values)
                )
                for row, values in enumerate(grid)
            )
        if self.strategy != "recolor_nonbackground" or self.output_color is None:
            raise ValueError("unknown local rewrite strategy")
        background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
        output = tuple(
            tuple(background if cell == background else self.output_color for cell in row)
            for row in grid
        )
        if output == grid:
            raise ValueError("program made no change")
        return output


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[LocalRewriteProgram, ...]:
    typed = tuple((_grid(source), _grid(target)) for source, target in training_pairs)
    if any(
        (len(source), len(source[0])) != (len(target), len(target[0]))
        for source, target in typed
    ):
        return ()
    changed_outputs = {
        target[row][column]
        for source, target in typed
        for row in range(len(source))
        for column in range(len(source[0]))
        if source[row][column] != target[row][column]
    }
    candidates = [
        LocalRewriteProgram(strategy="delete_unique_nonbackground_count"),
        LocalRewriteProgram(strategy="swap_interior_colors_within_uniform_border"),
    ]
    if len(changed_outputs) == 1:
        candidates.append(LocalRewriteProgram(next(iter(changed_outputs))))
        candidates.append(
            LocalRewriteProgram(
                next(iter(changed_outputs)), "recolor_nonbackground_isolated_from_border"
            )
        )
    exact = []
    for program in candidates:
        try:
            if all(program.evaluate(source) == target for source, target in typed):
                exact.append(program)
        except (IndexError, TypeError, ValueError):
            pass
    return tuple(exact)
