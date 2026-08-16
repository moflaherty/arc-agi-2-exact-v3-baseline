"""Finite candidate source for reusable private strategy templates."""

from __future__ import annotations

from collections import Counter
from itertools import permutations

from arc_skill_engine._internal.bounded_search_v1 import CandidateProposal, ExecutionEnvelope, SearchBudget, SearchOutcome, TrainingPair, run_search

from .strategies import Grid, Strategy, StrategyProgram, evaluate_strategy


def _grid(value: object) -> Grid:
    if type(value) is not list or not value or any(type(row) is not list or not row for row in value):
        raise TypeError("training grids must be non-empty exact lists")
    if any(len(row) != len(value[0]) or any(type(cell) is not int for cell in row) for row in value):
        raise ValueError("training grids must be rectangular exact integers")
    return tuple(tuple(row) for row in value)


def _programs(typed: tuple[TrainingPair[Grid, Grid], ...]) -> tuple[StrategyProgram, ...]:
    colors = sorted({cell for pair in typed for row in pair.input for cell in row})
    output_colors = sorted({cell for pair in typed for row in pair.output for cell in row})
    background = Counter(cell for pair in typed for row in pair.input for cell in row).most_common(1)[0][0]
    foreground = tuple(color for color in colors if color != background)
    programs = [
        StrategyProgram(Strategy.PROJECT_EXTERNAL_MARKERS_TO_RECTANGLE),
        StrategyProgram(Strategy.COMPLETE_REFLECTION_PANEL_BLOCK),
        StrategyProgram(Strategy.MODAL_CELL_BLOCK_STAMP),
    ]
    programs.extend(StrategyProgram(Strategy.MODAL_REFLECTION_ORBIT_REPAIR, color) for color in colors)
    programs.extend(StrategyProgram(Strategy.NEAREST_PARALLEL_BOUNDARY_RECOLOR, color) for color in colors)
    programs.extend(
        StrategyProgram(Strategy.MOVE_SPECIAL_MARKER_TOWARD_EXTERNAL, special, marker)
        for special in colors for marker in colors if special != marker
    )
    programs.extend(
        StrategyProgram(Strategy.MARKED_SEGMENT_CODE_SUBSTITUTION, codebook=codebook)
        for codebook in permutations(colors, 4)
    )
    programs.extend(
        StrategyProgram(Strategy.EQUAL_PANEL_PRIORITY_OVERLAY, parameters=priority)
        for priority in permutations(foreground, min(4, len(foreground)))
    )
    programs.extend(
        StrategyProgram(Strategy.LOCAL_WINDOW_TEMPLATE_COMPLETION, parameters=(pattern, blank, center, edge))
        for pattern in colors for blank in colors for center in output_colors for edge in output_colors
        if pattern != blank and center != edge
    )
    programs.extend(
        StrategyProgram(Strategy.MARKER_DIRECTED_REFLECTION_COMPLETION, parameters=(marker, target, output_background))
        for marker in colors for target in colors for output_background in output_colors
        if len({marker, target, output_background}) == 3
    )
    programs.extend(
        StrategyProgram(Strategy.MARKER_DIRECTED_REFLECTION_COMPLETION, parameters=(marker, -1, output_background))
        for marker in colors for output_background in output_colors if marker != output_background
    )
    programs.extend(
        StrategyProgram(Strategy.COMPLETE_ONE_CELL_RECTANGLE, parameters=(source, fill))
        for source in colors for fill in output_colors if source != fill
    )
    programs.extend(
        StrategyProgram(Strategy.RECOLOR_MULTI_CELL_BACKGROUND_COMPONENTS, parameters=(source, fill))
        for source in colors for fill in output_colors if source != fill
    )
    programs.extend(
        StrategyProgram(Strategy.REFLECT_SELECTED_COMPONENT, parameters=(color, axis))
        for color in colors for axis in (0, 1)
    )
    programs.extend(
        StrategyProgram(Strategy.MOVE_EDGE_CODED_COMPONENTS, parameters=(vacated,))
        for vacated in output_colors
    )
    programs.extend(
        StrategyProgram(Strategy.FILL_BOUNDS_AND_PROJECT_OPENINGS, parameters=(boundary, fill))
        for boundary in colors for fill in output_colors if boundary != fill
    )

    return tuple(programs)


def search_strategy_program(*, training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...], budget: SearchBudget) -> SearchOutcome:
    typed = tuple(TrainingPair(_grid(source), _grid(target)) for source, target in training_pairs)
    programs = _programs(typed)

    def execute(program: object, source: Grid) -> ExecutionEnvelope[Grid]:
        try:
            return ExecutionEnvelope(evaluate_strategy(program, source))
        except ValueError:
            return ExecutionEnvelope(())

    return run_search(
        proposals=tuple(CandidateProposal(program.structural_key, program, program.description_length) for program in programs),
        training_pairs=typed,
        execute=execute,
        budget=budget,
    )
