"""Offline puzzle ingestion and deterministic solver orchestration."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from arc_skill_engine._internal.solver_episode_v1 import (
    EpisodeBudget,
    EpisodeStatus,
    load_development_candidates,
    solve_episode_with_dedup_invariant_fallback,
)


Grid = tuple[tuple[int, ...], ...]


def _canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _validate_grid(value: object, name: str) -> list[list[int]]:
    if not isinstance(value, list) or not value or not all(isinstance(row, list) and row for row in value):
        raise ValueError(f"{name} must be a nonempty rectangular grid")
    width = len(value[0])
    if any(len(row) != width for row in value):
        raise ValueError(f"{name} must be rectangular")
    if any(type(cell) is not int or not 0 <= cell <= 9 for row in value for cell in row):
        raise ValueError(f"{name} cells must be exact integers from 0 through 9")
    return value


@dataclass(frozen=True, slots=True)
class PuzzleRunResult:
    value: dict[str, object]

    def canonical_bytes(self) -> bytes:
        return _canonical(self.value)


def run_puzzle(
    puzzle: object,
    *,
    candidate_release: Path,
    budget: EpisodeBudget = EpisodeBudget(),
) -> PuzzleRunResult:
    """Solve from training pairs and test inputs; test outputs are never read."""
    if not isinstance(puzzle, dict):
        raise ValueError("puzzle must be an object")
    training = puzzle.get("train")
    tests = puzzle.get("test")
    if not isinstance(training, list) or not training or not isinstance(tests, list) or not tests:
        raise ValueError("puzzle requires nonempty train and test arrays")
    training_pairs = []
    for index, pair in enumerate(training):
        if not isinstance(pair, dict) or set(pair) != {"input", "output"}:
            raise ValueError(f"train[{index}] requires exactly input and output")
        training_pairs.append((
            _validate_grid(pair["input"], f"train[{index}].input"),
            _validate_grid(pair["output"], f"train[{index}].output"),
        ))
    test_inputs = []
    for index, pair in enumerate(tests):
        if not isinstance(pair, dict) or "input" not in pair:
            raise ValueError(f"test[{index}] requires input")
        # Intentionally do not access or validate pair["output"].
        test_inputs.append(_validate_grid(pair["input"], f"test[{index}].input"))
    identity_input = {"test": [{"input": value} for value in test_inputs], "train": training}
    input_sha256 = hashlib.sha256(_canonical(identity_input)).hexdigest()
    records = load_development_candidates(candidate_release.resolve())
    outcome = solve_episode_with_dedup_invariant_fallback(
        training_pairs=tuple(training_pairs),
        test_inputs=tuple(test_inputs),
        candidate_records=records,
        budget=budget,
    )
    trace = [
        {
            "exact": attempt.exact,
            "identity": attempt.identity,
            "mismatches_by_pair": list(attempt.mismatches_by_pair),
            "source": attempt.source,
            "structural_key": attempt.structural_key,
        }
        for attempt in outcome.trace
    ]
    value: dict[str, object] = {
        "attempted_candidates": outcome.attempted_candidates,
        "hosted_model": {"called": False, "disposition": "DISABLED_BY_POLICY"},
        "input_sha256": input_sha256,
        "schema": "arc-skill-engine.experimental-puzzle-run.v1",
        "selected_identity": outcome.selected_identity,
        "selected_source": outcome.selected_source,
        "status": outcome.status.value,
        "test_outputs_accessed": False,
        "trace": trace,
    }
    if outcome.status is EpisodeStatus.SOLVED:
        value["predictions"] = [[list(row) for row in grid] for grid in outcome.predictions[0]]
    else:
        value["predictions"] = []
        value["fallback"] = {
            "constraints": list(outcome.fallback.constraints) if outcome.fallback else [],
            "disposition": outcome.fallback.disposition if outcome.fallback else "UNKNOWN",
            "model_called": False,
            "scene_facts": list(outcome.fallback.scene_facts) if outcome.fallback else [],
        }
    return PuzzleRunResult(value)


def run_puzzle_path(
    path: Path,
    *,
    candidate_release: Path,
    budget: EpisodeBudget = EpisodeBudget(),
) -> PuzzleRunResult:
    """Read one explicit puzzle path and run it offline."""
    resolved = path.resolve(strict=True)
    if not resolved.is_file():
        raise ValueError("puzzle path must be a file")
    return run_puzzle(json.loads(resolved.read_text(encoding="utf-8")), candidate_release=candidate_release, budget=budget)
