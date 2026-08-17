"""Deterministic, finite, private train-only candidate search."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Iterable
from typing import TypeVar

from .model import (
    CandidateProposal,
    CandidateResult,
    ExecutionEnvelope,
    SearchBudget,
    SearchOutcome,
    SearchStatus,
    TrainingPair,
)


InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")


def _identity(structural_key: str) -> str:
    return "candidate:sha256:" + hashlib.sha256(structural_key.encode("utf-8", errors="strict")).hexdigest()


def _mismatches(actual: object, expected: object) -> int:
    if type(actual) is not type(expected):
        return 1
    if type(expected) in (tuple, list):
        if len(actual) != len(expected):
            return abs(len(actual) - len(expected)) + min(len(actual), len(expected))
        return sum(_mismatches(left, right) for left, right in zip(actual, expected, strict=True))
    if type(expected) is dict:
        if actual.keys() != expected.keys():
            return len(actual.keys() ^ expected.keys()) + len(actual.keys() & expected.keys())
        return sum(_mismatches(actual[key], expected[key]) for key in sorted(expected, key=repr))
    return 0 if actual == expected else 1


def _contains_prohibited_surface(value: object) -> bool:
    prohibited = {"test", "test_output", "expected_test_output", "validator", "sealed"}
    if type(value) is dict:
        if any(type(key) is str and key.lower() in prohibited for key in value):
            return True
        return any(_contains_prohibited_surface(item) for item in value.values())
    if type(value) in (tuple, list):
        return any(_contains_prohibited_surface(item) for item in value)
    return False


def run_search(
    *,
    proposals: Iterable[CandidateProposal],
    training_pairs: tuple[TrainingPair[InputT, OutputT], ...],
    execute: Callable[[object, InputT], ExecutionEnvelope[OutputT]],
    budget: SearchBudget,
    clock: Callable[[], float] = time.monotonic,
) -> SearchOutcome:
    """Enumerate, deduplicate, rank, execute, and exactly validate finite proposals."""

    if type(training_pairs) is not tuple or not training_pairs:
        raise ValueError("training_pairs must be one non-empty exact tuple")
    if any(type(pair) is not TrainingPair for pair in training_pairs):
        raise TypeError("every training pair must be exact TrainingPair")
    if type(budget) is not SearchBudget:
        raise TypeError("budget must be one exact SearchBudget")
    if not callable(execute):
        raise TypeError("execute must be callable")
    if not callable(clock):
        raise TypeError("clock must be callable")
    if any(_contains_prohibited_surface(pair.input) or _contains_prohibited_surface(pair.output) for pair in training_pairs):
        raise ValueError("training pairs contain a prohibited test or validator surface")

    started = clock()
    if type(started) not in (int, float):
        raise TypeError("clock must return an exact numeric timestamp")

    def elapsed() -> bool:
        current = clock()
        if type(current) not in (int, float):
            raise TypeError("clock must return an exact numeric timestamp")
        return current - started >= budget.max_elapsed_seconds

    generated = 0
    duplicates = 0
    merged: dict[str, tuple[CandidateProposal, list[str]]] = {}
    source_exhausted = True
    try:
        for proposal in proposals:
            if elapsed():
                source_exhausted = False
                break
            if generated >= budget.max_generated:
                source_exhausted = False
                break
            generated += 1
            if type(proposal) is not CandidateProposal:
                return SearchOutcome(SearchStatus.CONFORMANCE_FAILURE, generated, len(merged), 0, duplicates, None, (), "malformed candidate proposal")
            if proposal.structural_key in merged:
                duplicates += 1
                merged[proposal.structural_key][1].extend(proposal.parents)
                continue
            if len(merged) >= budget.max_unique:
                source_exhausted = False
                break
            merged[proposal.structural_key] = (proposal, list(proposal.parents))
    except Exception:
        return SearchOutcome(SearchStatus.CONFORMANCE_FAILURE, generated, len(merged), 0, duplicates, None, (), "candidate source raised")

    ranked = sorted((item[0] for item in merged.values()), key=lambda item: (item.description_length, item.structural_key))
    results: list[CandidateResult] = []
    best: int | None = None
    non_improving = 0
    for proposal in ranked:
        if len(results) >= budget.max_executed or non_improving >= budget.max_non_improving or elapsed():
            break
        try:
            envelopes = tuple(execute(proposal.program, pair.input) for pair in training_pairs)
            if any(type(envelope) is not ExecutionEnvelope for envelope in envelopes):
                return SearchOutcome(SearchStatus.CONFORMANCE_FAILURE, generated, len(merged), len(results), duplicates, best, tuple(results), "executor returned a malformed envelope")
            mismatches = tuple(_mismatches(envelope.output, pair.output) for envelope, pair in zip(envelopes, training_pairs, strict=True))
        except Exception:
            return SearchOutcome(SearchStatus.CONFORMANCE_FAILURE, generated, len(merged), len(results), duplicates, best, tuple(results), "executor raised or returned an invalid value")
        total = sum(mismatches)
        parents = tuple(dict.fromkeys(merged[proposal.structural_key][1]))
        primary_parents = tuple(dict.fromkeys(proposal.parents))
        duplicate_parents = tuple(parent for parent in parents if parent not in primary_parents)
        result = CandidateResult(
            _identity(proposal.structural_key), proposal.structural_key, proposal.description_length,
            primary_parents, duplicate_parents, mismatches, total, total == 0,
        )
        results.append(result)
        if total == 0:
            return SearchOutcome(SearchStatus.EXACT, generated, len(merged), len(results), duplicates, 0, tuple(results), "training exact candidate found")
        if best is None or total < best:
            best, non_improving = total, 0
        else:
            non_improving += 1

    fully_executed = len(results) == len(ranked)
    if source_exhausted and fully_executed:
        status, reason = SearchStatus.CAPABILITY_GAP, "finite declared candidate domain exhausted without exactness"
    else:
        status, reason = SearchStatus.EXHAUSTED, "one or more hard search budgets exhausted"
    return SearchOutcome(status, generated, len(merged), len(results), duplicates, best, tuple(results), reason)
