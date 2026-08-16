"""Finite selector-derived candidate source over private scene strategies."""

from __future__ import annotations

from arc_skill_engine._internal.bounded_search_v1 import CandidateProposal, ExecutionEnvelope, SearchBudget, SearchOutcome, TrainingPair, run_search

from .strategies import Grid, SceneProgram, Strategy, evaluate_scene_program


def _grid(value: object) -> Grid:
    if type(value) is not list or not value or any(type(row) is not list or not row for row in value):
        raise TypeError("training grid must be one non-empty exact list grid")
    if any(any(type(cell) is not int for cell in row) or len(row) != len(value[0]) for row in value):
        raise ValueError("training grid must be rectangular exact integers")
    return tuple(tuple(row) for row in value)


def _programs(typed: tuple[TrainingPair[Grid, Grid], ...]) -> tuple[SceneProgram, ...]:
    input_colors = sorted({cell for pair in typed for row in pair.input for cell in row})
    output_colors = sorted({cell for pair in typed for row in pair.output for cell in row})
    programs = [
        SceneProgram(Strategy.EXTRACT_UNIFORM_PANEL_RECTANGLE),
        SceneProgram(Strategy.SUMMARIZE_PANELS_BY_MODAL_NONZERO),
    ]
    programs.extend(
        SceneProgram(Strategy.COMPLETE_COMPONENT_RECTANGLE, selected, target)
        for selected in input_colors for target in output_colors if selected != target
    )
    programs.extend(
        SceneProgram(Strategy.COLOR_MASK_RENDER, selected, target, background)
        for selected in input_colors for target in output_colors for background in output_colors if target != background
    )
    programs.extend(
        SceneProgram(Strategy.COLOR_MASK_TO_MODAL_OTHER, selected_color=selected, background_color=background)
        for selected in input_colors for background in output_colors
    )
    return tuple(programs)


def search_scene_program(*, training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...], budget: SearchBudget) -> SearchOutcome:
    typed = tuple(TrainingPair(_grid(source), _grid(target)) for source, target in training_pairs)
    programs = _programs(typed)
    proposals = tuple(CandidateProposal(program.structural_key, program, program.description_length) for program in programs)

    def execute(program: object, source: Grid) -> ExecutionEnvelope[Grid]:
        try:
            return ExecutionEnvelope(evaluate_scene_program(program, source))
        except ValueError:
            return ExecutionEnvelope(())

    return run_search(
        proposals=proposals,
        training_pairs=typed,
        execute=execute,
        budget=budget,
    )
