"""Bounded relational rearrangements that conserve every color count."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


@dataclass(frozen=True, slots=True)
class MassRearrangementProgram:
    strategy: str

    @property
    def structural_key(self) -> str:
        return f"mass_rearrangement:{self.strategy}"

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        if self.strategy == "alternate_two_uniform_rows":
            if len(grid) != 2 or any(len(set(row)) != 1 for row in grid):
                raise ValueError("requires two uniform rows")
            first, second = grid[0][0], grid[1][0]
            if first == second:
                raise ValueError("row colors must differ")
            return tuple(
                tuple((first, second)[(row + column) % 2] for column in range(len(grid[0])))
                for row in range(2)
            )
        if self.strategy == "move_center_2x2_to_corners":
            if len(grid) != 4 or len(grid[0]) != 4:
                raise ValueError("requires a four by four grid")
            background = Counter(cell for row in grid for cell in row).most_common(1)[0][0]
            if any(
                grid[row][column] == background
                for row in (1, 2)
                for column in (1, 2)
            ):
                raise ValueError("requires a solid foreground center")
            if any(
                grid[row][column] != background
                for row in range(4)
                for column in range(4)
                if row not in (1, 2) or column not in (1, 2)
            ):
                raise ValueError("requires an otherwise blank canvas")
            result = [[background] * 4 for _ in range(4)]
            for row, column in ((0, 0), (0, 3), (3, 0), (3, 3)):
                source_row = 1 if row == 0 else 2
                source_column = 1 if column == 0 else 2
                result[row][column] = grid[source_row][source_column]
            return tuple(tuple(row) for row in result)
        if self.strategy == "reverse_row_blocks_of_two":
            if len(grid) % 2:
                raise ValueError("row count must be divisible by two")
            blocks = tuple(grid[index : index + 2] for index in range(0, len(grid), 2))
            return tuple(row for block in reversed(blocks) for row in block)
        if self.strategy == "swap_adjacent_row_pairs_around_center":
            if len(grid) % 2 != 1:
                raise ValueError("row count must be odd")
            middle = len(grid) // 2
            if middle % 2:
                raise ValueError("each side of center must contain complete pairs")
            result = list(grid)
            for start in range(0, middle, 2):
                result[start], result[start + 1] = result[start + 1], result[start]
            for start in range(middle + 1, len(grid), 2):
                result[start], result[start + 1] = result[start + 1], result[start]
            return tuple(result)
        raise ValueError("unknown rearrangement strategy")


def search(
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
) -> tuple[MassRearrangementProgram, ...]:
    exact = []
    for strategy in (
        "alternate_two_uniform_rows",
        "move_center_2x2_to_corners",
        "reverse_row_blocks_of_two",
        "swap_adjacent_row_pairs_around_center",
    ):
        program = MassRearrangementProgram(strategy)
        try:
            if all(
                program.evaluate(source) == _grid(target)
                for source, target in training_pairs
            ) and any(_grid(source) != _grid(target) for source, target in training_pairs):
                exact.append(program)
        except (IndexError, TypeError, ValueError):
            pass
    return tuple(exact)
