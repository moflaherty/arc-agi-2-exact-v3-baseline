"""Deterministically combine existing train-only search families."""

from __future__ import annotations

from dataclasses import dataclass

from arc_skill_engine._internal.bounded_search_v1 import CandidateResult, SearchBudget, SearchOutcome, SearchStatus
from arc_skill_engine._internal.grid_search_v1 import search_grid_program
from arc_skill_engine._internal.grid_search_v1.expressions import evaluate as evaluate_grid
from arc_skill_engine._internal.grid_search_v1.portfolio import _grid as grid_value
from arc_skill_engine._internal.grid_search_v1.portfolio import _proposals as grid_proposals
from arc_skill_engine._internal.scene_search_v1 import search_scene_program
from arc_skill_engine._internal.scene_search_v1.portfolio import _grid as scene_value
from arc_skill_engine._internal.scene_search_v1.portfolio import _programs as scene_programs
from arc_skill_engine._internal.scene_search_v1.strategies import evaluate_scene_program
from arc_skill_engine._internal.strategy_search_v1 import search_strategy_program
from arc_skill_engine._internal.strategy_search_v1.portfolio import _grid as strategy_value
from arc_skill_engine._internal.strategy_search_v1.portfolio import _programs as strategy_programs
from arc_skill_engine._internal.strategy_search_v1.strategies import evaluate_strategy
from arc_skill_engine._internal.bounded_search_v1 import TrainingPair


@dataclass(frozen=True, slots=True)
class FamilyResult:
    family: str
    outcome: SearchOutcome


@dataclass(frozen=True, slots=True)
class PortfolioOutcome:
    status: SearchStatus
    selected_family: str | None
    selected: CandidateResult | None
    generated: int
    executed: int
    families: tuple[FamilyResult, ...]


@dataclass(frozen=True, slots=True)
class PredictionOutcome:
    search: PortfolioOutcome
    predictions: tuple[tuple[tuple[int, ...], ...], ...]


def search_automatic_portfolio(
    *,
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    family_budget: SearchBudget,
) -> PortfolioOutcome:
    runners = (
        ("grid", search_grid_program),
        ("scene", search_scene_program),
        ("strategy", search_strategy_program),
    )
    families = tuple(
        FamilyResult(family, runner(training_pairs=training_pairs, budget=family_budget))
        for family, runner in runners
    )
    exact = [
        (result.description_length, family_index, result.structural_key, family.family, result)
        for family_index, family in enumerate(families)
        for result in family.outcome.results
        if result.exact
    ]
    if exact:
        _, _, _, selected_family, selected = min(exact)
        status = SearchStatus.EXACT
    else:
        selected_family = None
        selected = None
        status = SearchStatus.EXHAUSTED if any(family.outcome.status is SearchStatus.EXHAUSTED for family in families) else SearchStatus.CAPABILITY_GAP
    return PortfolioOutcome(
        status=status,
        selected_family=selected_family,
        selected=selected,
        generated=sum(family.outcome.generated for family in families),
        executed=sum(family.outcome.executed for family in families),
        families=families,
    )


def predict_automatic_portfolio(
    *,
    training_pairs: tuple[tuple[list[list[int]], list[list[int]]], ...],
    test_inputs: tuple[list[list[int]], ...],
    family_budget: SearchBudget,
) -> PredictionOutcome:
    search = search_automatic_portfolio(training_pairs=training_pairs, family_budget=family_budget)
    if search.selected is None or search.selected_family is None:
        return PredictionOutcome(search, ())
    structural_key = search.selected.structural_key
    if search.selected_family == "grid":
        typed = tuple(TrainingPair(grid_value(source), grid_value(target)) for source, target in training_pairs)
        programs = {proposal.structural_key: proposal.program for proposal in grid_proposals(typed, 2)}
        program = programs[structural_key]
        predictions = tuple(evaluate_grid(program, grid_value(value)) for value in test_inputs)
    elif search.selected_family == "scene":
        typed = tuple(TrainingPair(scene_value(source), scene_value(target)) for source, target in training_pairs)
        programs = {program.structural_key: program for program in scene_programs(typed)}
        program = programs[structural_key]
        predictions = tuple(evaluate_scene_program(program, scene_value(value)) for value in test_inputs)
    else:
        typed = tuple(TrainingPair(strategy_value(source), strategy_value(target)) for source, target in training_pairs)
        programs = {program.structural_key: program for program in strategy_programs(typed)}
        program = programs[structural_key]
        predictions = tuple(evaluate_strategy(program, strategy_value(value)) for value in test_inputs)
    return PredictionOutcome(search, predictions)
