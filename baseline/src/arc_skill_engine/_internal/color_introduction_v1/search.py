"""Infer region selection and color introduction from demonstrations."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product


Grid = tuple[tuple[int, ...], ...]
Point = tuple[int, int]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _components(grid: Grid, color: int, connectivity: int) -> tuple[frozenset[Point], ...]:
    remaining = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == color}
    result = []
    deltas = tuple(
        (delta_row, delta_column)
        for delta_row in (-1, 0, 1)
        for delta_column in (-1, 0, 1)
        if (delta_row or delta_column) and (connectivity == 8 or not (delta_row and delta_column))
    )
    while remaining:
        seed = min(remaining)
        component = {seed}
        stack = [seed]
        remaining.remove(seed)
        while stack:
            row, column = stack.pop()
            for delta_row, delta_column in deltas:
                neighbor = row + delta_row, column + delta_column
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    stack.append(neighbor)
        result.append(frozenset(component))
    return tuple(result)


def _properties(component: frozenset[Point], grid: Grid, peers: tuple[frozenset[Point], ...]) -> dict[str, bool]:
    rows = [row for row, _ in component]
    columns = [column for _, column in component]
    top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
    touches = top == 0 or bottom == len(grid) - 1 or left == 0 or right == len(grid[0]) - 1
    solid = len(component) == (bottom - top + 1) * (right - left + 1)
    sizes = [len(peer) for peer in peers]
    return {
        "all": True,
        "border": touches,
        "enclosed": not touches,
        "singleton": len(component) == 1,
        "non_singleton": len(component) > 1,
        "solid_rectangle": solid,
        "non_rectangle": not solid,
        "unique_size": sizes.count(len(component)) == 1,
        "unique_largest": sizes.count(max(sizes)) == 1 and len(component) == max(sizes),
        "unique_smallest": sizes.count(min(sizes)) == 1 and len(component) == min(sizes),
        "largest": len(component) == max(sizes),
        "smallest": len(component) == min(sizes),
    }


@dataclass(frozen=True, slots=True)
class RegionRecolorProgram:
    source_color: int
    output_color: int
    connectivity: int
    predicate: str

    @property
    def structural_key(self) -> str:
        return f"color_introduction:region:{self.source_color}>{self.output_color}:c{self.connectivity}:{self.predicate}"

    @property
    def description_length(self) -> int:
        return 4

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        peers = _components(grid, self.source_color, self.connectivity)
        selected = [component for component in peers if _properties(component, grid, peers)[self.predicate]]
        if not selected or len(selected) == len(peers) and self.predicate != "all":
            raise ValueError("region predicate was not selective")
        result = [list(row) for row in grid]
        for component in selected:
            for row, column in component:
                result[row][column] = self.output_color
        return tuple(tuple(row) for row in result)


def search(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[RegionRecolorProgram, ...]:
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    if any((len(source), len(source[0])) != (len(target), len(target[0])) for source, target in zip(inputs, targets)):
        return ()
    input_colors = sorted(set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs)))
    output_colors = sorted(set(cell for grid in targets for row in grid for cell in row))
    predicates = (
        "all", "border", "enclosed", "singleton", "non_singleton", "solid_rectangle",
        "non_rectangle", "unique_size", "unique_largest", "unique_smallest", "largest", "smallest",
    )
    programs = []
    for source, output, connectivity, predicate in product(input_colors, output_colors, (4, 8), predicates):
        if source == output:
            continue
        program = RegionRecolorProgram(source, output, connectivity, predicate)
        try:
            if all(program.evaluate(value) == target for value, target in zip(inputs, targets)):
                programs.append(program)
        except (KeyError, ValueError):
            continue
    return tuple(sorted(programs, key=lambda program: (program.description_length, program.structural_key)))


def _selected(grid: Grid, source: int, reference: int, selector: str) -> set[Point]:
    source_points = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == source}
    references = {(row, column) for row in range(len(grid)) for column in range(len(grid[0])) if grid[row][column] == reference}
    if not references:
        raise ValueError("reference color absent")
    if selector == "adjacent4":
        return {point for point in source_points if any(abs(point[0] - row) + abs(point[1] - column) == 1 for row, column in references)}
    if selector == "adjacent8":
        return {point for point in source_points if any(max(abs(point[0] - row), abs(point[1] - column)) == 1 for row, column in references)}
    if selector == "same_row":
        rows = {row for row, _ in references}
        return {point for point in source_points if point[0] in rows}
    if selector == "same_column":
        columns = {column for _, column in references}
        return {point for point in source_points if point[1] in columns}
    if selector == "same_row_or_column":
        rows, columns = {row for row, _ in references}, {column for _, column in references}
        return {point for point in source_points if point[0] in rows or point[1] in columns}
    if selector == "same_diagonal":
        return {point for point in source_points if any(abs(point[0] - row) == abs(point[1] - column) for row, column in references)}
    if selector in {"nearest", "farthest"}:
        distances = {
            point: min(abs(point[0] - row) + abs(point[1] - column) for row, column in references)
            for point in source_points
        }
        if not distances:
            return set()
        extreme = min(distances.values()) if selector == "nearest" else max(distances.values())
        return {point for point, distance in distances.items() if distance == extreme}
    if selector in {"between_row", "between_column"}:
        selected = set()
        if selector == "between_row":
            for row in range(len(grid)):
                columns = sorted(column for candidate_row, column in references if candidate_row == row)
                if len(columns) >= 2:
                    selected |= {(row, column) for column in range(columns[0], columns[-1] + 1)} & source_points
        else:
            for column in range(len(grid[0])):
                rows = sorted(row for row, candidate_column in references if candidate_column == column)
                if len(rows) >= 2:
                    selected |= {(row, column) for row in range(rows[0], rows[-1] + 1)} & source_points
        return selected
    rows, columns = [row for row, _ in references], [column for _, column in references]
    top, bottom, left, right = min(rows), max(rows), min(columns), max(columns)
    if selector == "inside_reference_bbox":
        return {point for point in source_points if top <= point[0] <= bottom and left <= point[1] <= right}
    if selector == "outside_reference_bbox":
        return {point for point in source_points if not (top <= point[0] <= bottom and left <= point[1] <= right)}
    source_components = _components(grid, source, 4)
    if selector in {"component_adjacent4", "component_adjacent8"}:
        diagonal = selector == "component_adjacent8"
        return set().union(
            *(
                component
                for component in source_components
                if any(
                    (max(abs(point[0] - row), abs(point[1] - column)) == 1 if diagonal else abs(point[0] - row) + abs(point[1] - column) == 1)
                    for point in component
                    for row, column in references
                )
            ),
            set(),
        )
    if selector == "component_inside_reference_bbox":
        return set().union(*(component for component in source_components if all(top <= row <= bottom and left <= column <= right for row, column in component)), set())
    if selector == "component_aligned":
        reference_rows, reference_columns = {row for row, _ in references}, {column for _, column in references}
        return set().union(*(component for component in source_components if any(row in reference_rows or column in reference_columns for row, column in component)), set())
    if selector == "component_nearest":
        if not source_components:
            return set()
        distances = {component: min(abs(point[0] - row) + abs(point[1] - column) for point in component for row, column in references) for component in source_components}
        nearest = min(distances.values())
        return set().union(*(component for component, distance in distances.items() if distance == nearest), set())
    raise ValueError("unknown marker selector")


@dataclass(frozen=True, slots=True)
class MarkerRecolorProgram:
    source_color: int
    reference_color: int
    output_color: int
    selector: str

    @property
    def structural_key(self) -> str:
        return f"color_introduction:marker:{self.source_color}>{self.output_color}:ref={self.reference_color}:{self.selector}"

    @property
    def description_length(self) -> int:
        return 4

    def evaluate(self, value: list[list[int]] | Grid) -> Grid:
        grid = _grid(value)
        selected = _selected(grid, self.source_color, self.reference_color, self.selector)
        if not selected:
            raise ValueError("marker selector made no selection")
        result = [list(row) for row in grid]
        for row, column in selected:
            result[row][column] = self.output_color
        return tuple(tuple(row) for row in result)


def search_markers(training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...]) -> tuple[MarkerRecolorProgram, ...]:
    inputs = tuple(_grid(source) for source, _ in training_pairs)
    targets = tuple(_grid(target) for _, target in training_pairs)
    input_colors = sorted(set.intersection(*(set(cell for row in grid for cell in row) for grid in inputs)))
    output_colors = sorted(set(cell for grid in targets for row in grid for cell in row))
    selectors = ("adjacent4", "adjacent8", "same_row", "same_column", "same_row_or_column", "same_diagonal", "nearest", "farthest", "between_row", "between_column", "inside_reference_bbox", "outside_reference_bbox", "component_adjacent4", "component_adjacent8", "component_inside_reference_bbox", "component_aligned", "component_nearest")
    programs = []
    for source, reference, output, selector in product(input_colors, input_colors, output_colors, selectors):
        if len({source, reference, output}) < 3:
            continue
        program = MarkerRecolorProgram(source, reference, output, selector)
        try:
            if all(program.evaluate(value) == target for value, target in zip(inputs, targets)):
                programs.append(program)
        except ValueError:
            continue
    return tuple(sorted(programs, key=lambda program: (program.description_length, program.structural_key)))
