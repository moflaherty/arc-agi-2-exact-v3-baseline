"""Task-agnostic finite candidate generation wired to the bounded search kernel."""

from __future__ import annotations

from arc_skill_engine._internal.bounded_search_v1 import (
    CandidateProposal,
    ExecutionEnvelope,
    SearchBudget,
    SearchOutcome,
    TrainingPair,
    run_search,
)

from .expressions import Axis, Grid, GridExpression, Operation, evaluate


def _grid(value: object) -> Grid:
    if type(value) is not list or not value or any(type(row) is not list or not row for row in value):
        raise TypeError("training grids must be non-empty exact lists of exact rows")
    width = len(value[0])
    if any(len(row) != width or any(type(cell) is not int for cell in row) for row in value):
        raise ValueError("training grids must be rectangular exact integer grids")
    return tuple(tuple(row) for row in value)


def _proposals(pairs: tuple[TrainingPair[Grid, Grid], ...], max_depth: int) -> tuple[CandidateProposal, ...]:
    if type(max_depth) is not int or max_depth not in (1, 2):
        raise ValueError("max_depth must be exact integer 1 or 2")
    base = GridExpression(Operation.INPUT)
    expressions = {base.structural_key: base}
    frontier = (base,)
    input_colors = sorted({cell for pair in pairs for row in pair.input for cell in row})
    output_colors = sorted({cell for pair in pairs for row in pair.output for cell in row})
    ratios = []
    for pair in pairs:
        if len(pair.output) % len(pair.input) or len(pair.output[0]) % len(pair.input[0]):
            ratios = []
            break
        ratios.append((len(pair.output) // len(pair.input), len(pair.output[0]) // len(pair.input[0])))
    common_ratio = ratios[0] if ratios and len(set(ratios)) == 1 else None
    output_shapes = {(len(pair.output), len(pair.output[0])) for pair in pairs}
    common_output_shape = next(iter(output_shapes)) if len(output_shapes) == 1 else None
    shape_changes = any(
        len(pair.input) != len(pair.output) or len(pair.input[0]) != len(pair.output[0])
        for pair in pairs
    )
    for _depth in range(1, max_depth + 1):
        next_frontier = []
        for child in frontier:
            candidates = [
                GridExpression(Operation.REFLECT, (child,), axis=Axis.ROWS),
                GridExpression(Operation.REFLECT, (child,), axis=Axis.COLUMNS),
            ]
            if shape_changes:
                candidates.extend((
                    GridExpression(Operation.CONCATENATE, (child, GridExpression(Operation.REFLECT, (child,), axis=Axis.ROWS)), axis=Axis.ROWS),
                    GridExpression(Operation.CONCATENATE, (child, GridExpression(Operation.REFLECT, (child,), axis=Axis.COLUMNS)), axis=Axis.COLUMNS),
                    GridExpression(Operation.CONCATENATE, (GridExpression(Operation.REFLECT, (child,), axis=Axis.ROWS), child), axis=Axis.ROWS),
                    GridExpression(Operation.CONCATENATE, (GridExpression(Operation.REFLECT, (child,), axis=Axis.COLUMNS), child), axis=Axis.COLUMNS),
                ))
            if common_ratio and common_ratio[0] > 0 and common_ratio[1] > 0:
                candidates.append(GridExpression(Operation.PERIODIC_EXTEND, (child,), row_factor=common_ratio[0], column_factor=common_ratio[1]))
            if common_output_shape:
                candidates.append(
                    GridExpression(
                        Operation.PERIODIC_TO_SHAPE,
                        (child,),
                        row_factor=common_output_shape[0],
                        column_factor=common_output_shape[1],
                    )
                )
            if all(len(pair.output) == len(pair.input) ** 2 and len(pair.output[0]) == len(pair.input[0]) ** 2 for pair in pairs):
                candidates.append(GridExpression(Operation.TILE_BY_SOURCE_EXTENT, (child,)))
            if not shape_changes:
                candidates.extend(
                    GridExpression(Operation.RECOLOR, (child,), source_color=source, target_color=target)
                    for source in input_colors
                    for target in output_colors
                    if source != target
                )
                candidates.extend(
                    GridExpression(
                        Operation.COLOR_MASK_RENDER,
                        (child,),
                        source_color=source,
                        target_color=target,
                        background_color=background,
                    )
                    for source in input_colors
                    for target in output_colors
                    for background in output_colors
                    if target != background
                )
            for candidate in candidates:
                if candidate.description_length > max_depth + 2 or candidate.structural_key in expressions:
                    continue
                expressions[candidate.structural_key] = candidate
                next_frontier.append(candidate)
        frontier = tuple(next_frontier)
    return tuple(
        CandidateProposal(expression.structural_key, expression, expression.description_length)
        for expression in expressions.values()
    )


def search_grid_program(
    *,
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    budget: SearchBudget,
    max_depth: int = 2,
) -> SearchOutcome:
    """Search one finite grammar using training examples only."""

    if type(training_pairs) is not tuple or not training_pairs:
        raise ValueError("training_pairs must be one non-empty exact tuple")
    typed_pairs = tuple(TrainingPair(_grid(source), _grid(target)) for source, target in training_pairs)
    proposals = _proposals(typed_pairs, max_depth)
    return run_search(
        proposals=proposals,
        training_pairs=typed_pairs,
        execute=lambda program, source: ExecutionEnvelope(evaluate(program, source)),
        budget=budget,
    )
