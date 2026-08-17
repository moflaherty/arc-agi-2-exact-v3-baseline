"""Conservative second-stage solver wrapper for dedup-invariant programs."""

from __future__ import annotations

from dataclasses import dataclass, replace

from arc_skill_engine._internal.enumerator_v1 import find_dedup_invariant_programs

from .episode import (
    Attempt,
    CandidateRecord,
    EpisodeBudget,
    EpisodeOutcome,
    EpisodeStatus,
    FallbackRequest,
    Pair,
    solve_episode,
)


@dataclass(frozen=True, slots=True)
class DedupInvariantBudget:
    max_programs: int = 128
    enumeration_timeout_seconds: float = 2.0

    def __post_init__(self) -> None:
        if type(self.max_programs) is not int or self.max_programs <= 0:
            raise ValueError("fallback max_programs must be a positive exact integer")
        if (
            type(self.enumeration_timeout_seconds) is not float
            or self.enumeration_timeout_seconds <= 0
        ):
            raise ValueError("fallback seconds must be a positive exact float")


def _fallback_request(
    production: EpisodeOutcome,
    *,
    disposition: str,
    attempted_candidates: int,
    constraint: str,
) -> FallbackRequest:
    assert production.fallback is not None
    return replace(
        production.fallback,
        disposition=disposition,
        attempted_candidates=attempted_candidates,
        search_trace=production.trace,
        constraints=production.fallback.constraints + (constraint,),
    )


def solve_episode_with_dedup_invariant_fallback(
    *,
    training_pairs: tuple[Pair, ...],
    test_inputs: tuple[list[list[int]], ...],
    candidate_records: tuple[CandidateRecord, ...] = (),
    budget: EpisodeBudget = EpisodeBudget(),
    fallback_budget: DedupInvariantBudget = DedupInvariantBudget(),
) -> EpisodeOutcome:
    """Run production unchanged, then a bounded fail-closed private fallback."""

    production = solve_episode(
        training_pairs=training_pairs,
        test_inputs=test_inputs,
        candidate_records=candidate_records,
        budget=budget,
    )
    if production.status is not EpisodeStatus.FALLBACK_REQUIRED:
        return production

    result = find_dedup_invariant_programs(
        training_pairs,
        enumeration_timeout_seconds=fallback_budget.enumeration_timeout_seconds,
    )
    if len(result.programs) > fallback_budget.max_programs:
        request = _fallback_request(
            production,
            disposition="DEDUP_INVARIANT_PROGRAM_BUDGET_EXHAUSTED",
            attempted_candidates=production.attempted_candidates,
            constraint=f"dedup_invariant_unique_states={result.unique_states}",
        )
        return replace(production, fallback=request)

    trace = list(production.trace)
    solutions: list[tuple[str, tuple[tuple[tuple[int, ...], ...], ...]]] = []
    for program in result.programs:
        trace.append(
            Attempt(
                "search:dedup_invariant",
                program.structural_key,
                program.structural_key,
                True,
                tuple(0 for _ in training_pairs),
            )
        )
        try:
            predictions = tuple(program.evaluate(value) for value in test_inputs)
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        solutions.append((program.structural_key, predictions))

    attempted = production.attempted_candidates + len(result.programs)
    distinct = {predictions for _, predictions in solutions}
    if len(distinct) == 1:
        identity, predictions = min(solutions, key=lambda item: item[0])
        return EpisodeOutcome(
            EpisodeStatus.SOLVED,
            (predictions,),
            identity,
            "search:dedup_invariant",
            attempted,
            tuple(trace),
            None,
        )
    constraint = (
        f"dedup_invariant_exhausted={str(result.enumeration_budget_exhausted).lower()};"
        f"unique_states={result.unique_states}"
    )
    disposition = (
        "DEDUP_INVARIANT_AMBIGUOUS"
        if distinct
        else "DETERMINISTIC_SEARCH_EXHAUSTED"
    )
    request = _fallback_request(
        replace(production, trace=tuple(trace)),
        disposition=disposition,
        attempted_candidates=attempted,
        constraint=constraint,
    )
    return EpisodeOutcome(
        EpisodeStatus.AMBIGUOUS if distinct else EpisodeStatus.FALLBACK_REQUIRED,
        tuple(sorted(distinct)),
        None,
        None,
        attempted,
        tuple(trace),
        request,
    )
