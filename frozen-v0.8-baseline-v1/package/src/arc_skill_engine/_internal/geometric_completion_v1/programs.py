"""Finite whole-scene symmetry completions."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class GeometricCompletionProgram:
    symmetry: str

    @property
    def structural_key(self) -> str:
        return f"geometric_completion:{self.symmetry}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        size = len(grid)
        if self.symmetry != "d4" or any(len(row) != size for row in grid):
            raise ValueError("D4 completion requires a square grid")
        background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
        output = [list(row) for row in grid]
        additions = 0
        for row, values in enumerate(grid):
            for column, color in enumerate(values):
                if color == background:
                    continue
                orbit = {
                    (row, column),
                    (row, size - 1 - column),
                    (size - 1 - row, column),
                    (size - 1 - row, size - 1 - column),
                    (column, row),
                    (column, size - 1 - row),
                    (size - 1 - column, row),
                    (size - 1 - column, size - 1 - row),
                }
                if any(output[r][c] not in {background, color} for r, c in orbit):
                    raise ValueError("symmetry orbit contains conflicting colors")
                for target_row, target_column in orbit:
                    if output[target_row][target_column] == background:
                        output[target_row][target_column] = color
                        additions += 1
        if not additions:
            raise ValueError("symmetry completion made no additions")
        return tuple(tuple(row) for row in output)


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[GeometricCompletionProgram, ...]:
    program = GeometricCompletionProgram("d4")
    try:
        if all(program.evaluate(source) == _grid(target) for source, target in training_pairs):
            return (program,)
    except (IndexError, TypeError, ValueError):
        pass
    return ()
