"""Deterministic confidence gates for non-emitting program proposals."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from .model import (
    Candidate,
    ColorSemantics,
    ConfidenceRecord,
    GateDisposition,
    GateResult,
    Grid,
    TrainingPair,
)


Search = Callable[[tuple[TrainingPair, ...]], tuple[Candidate, ...]]


def _grid(value: list[list[int]] | Grid) -> Grid:
    return tuple(tuple(row) for row in value)


def _safe_evaluate(candidate: Candidate, value: list[list[int]] | Grid) -> Grid | None:
    try:
        return _grid(candidate.program.evaluate(value))
    except (IndexError, KeyError, TypeError, ValueError):
        return None


def training_exact(candidate: Candidate, pairs: Sequence[TrainingPair]) -> bool:
    return bool(pairs) and all(
        _safe_evaluate(candidate, source) == _grid(target) for source, target in pairs
    )


def _gate(name: str, passed: bool, *observations: str) -> GateResult:
    return GateResult(
        gate=name,
        disposition=GateDisposition.PASS if passed else GateDisposition.FAIL,
        observations=tuple(observations),
    )


def _inapplicable(name: str, reason: str) -> GateResult:
    return GateResult(name, GateDisposition.INAPPLICABLE, (reason,))


def _recolor_grid(grid: list[list[int]] | Grid, mapping: dict[int, int]) -> Grid:
    return tuple(tuple(mapping[cell] for cell in row) for row in grid)


def _color_bijection(pairs: Sequence[TrainingPair]) -> dict[int, int]:
    colors = sorted({cell for pair in pairs for grid in pair for row in grid for cell in row})
    if len(colors) < 2:
        return {color: color for color in colors}
    return {color: colors[(index + 1) % len(colors)] for index, color in enumerate(colors)}


def _different_target(target: list[list[int]] | Grid) -> Grid:
    result = [list(row) for row in target]
    replacement = (result[0][0] + 1) % 10
    result[0][0] = replacement
    return _grid(result)


def _dimension_target(target: list[list[int]] | Grid) -> Grid:
    result = [list(row) for row in target]
    result.append(list(result[-1]))
    return _grid(result)


def _unsupported_transform_target(target: list[list[int]] | Grid) -> Grid:
    value = _grid(target)
    rotated = tuple(tuple(value[len(value) - 1 - row][column] for row in range(len(value))) for column in range(len(value[0])))
    return rotated if rotated != value else _dimension_target(value)


def _hostile_rejected(candidate: Candidate, pairs: tuple[TrainingPair, ...]) -> bool:
    return not training_exact(candidate, pairs)


def assess_candidate(
    *,
    candidate: Candidate,
    peers: tuple[Candidate, ...],
    training_pairs: tuple[TrainingPair, ...],
    search: Search,
    selector_ambiguity_rejected: bool | None = None,
    zero_policy_rejected: bool | None = None,
) -> ConfidenceRecord:
    """Assess one exact-search candidate without authorizing any prediction emission."""

    exact = training_exact(candidate, training_pairs)
    gates: list[GateResult] = [
        _gate("training_exact", exact, f"training_pairs={len(training_pairs)}")
    ]

    loo_rows: list[str] = []
    loo_pass = exact and len(training_pairs) > 1
    if loo_pass:
        for held_out, pair in enumerate(training_pairs):
            reduced = training_pairs[:held_out] + training_pairs[held_out + 1 :]
            fold = {item.identity: item for item in search(reduced)}
            matched = fold.get(candidate.identity)
            reconstructed = matched is not None and _safe_evaluate(matched, pair[0]) == _grid(pair[1])
            loo_rows.append(f"held_out={held_out};identity={matched is not None};exact={reconstructed}")
            loo_pass = loo_pass and reconstructed
    gates.append(
        _gate("leave_one_pair_out_identity_and_reconstruction", loo_pass, *loo_rows)
        if len(training_pairs) > 1
        else _inapplicable("leave_one_pair_out_identity_and_reconstruction", "fewer than two pairs")
    )

    reordered = tuple(reversed(training_pairs))
    reordered_ids = {item.identity for item in search(reordered)}
    gates.append(
        _gate(
            "training_pair_order_invariance",
            candidate.identity in reordered_ids,
            f"identity_present={candidate.identity in reordered_ids}",
        )
    )

    if candidate.color_semantics is ColorSemantics.RELATIONAL:
        mapping = _color_bijection(training_pairs)
        recolored = tuple(
            (_recolor_grid(source, mapping), _recolor_grid(target, mapping))
            for source, target in training_pairs
        )
        recolored_match = next(
            (item for item in search(recolored) if item.identity == candidate.identity), None
        )
        equivariant = recolored_match is not None and training_exact(recolored_match, recolored)
        gates.append(
            _gate(
                "color_bijection_equivariance",
                equivariant,
                f"colors={len(mapping)}",
                f"identity_present={recolored_match is not None}",
            )
        )
    else:
        gates.append(
            _inapplicable(
                "color_bijection_equivariance", "candidate does not declare relational color semantics"
            )
        )

    peer_ids = {item.identity for item in peers}
    selector_unique = len(peer_ids) == 1 and candidate.identity in peer_ids
    predictions_agree = all(
        len({_safe_evaluate(peer, source) for peer in peers}) == 1 for source, _ in training_pairs
    )
    gates.extend(
        (
            _gate("selector_uniqueness", selector_unique, f"distinct_candidates={len(peer_ids)}"),
            _gate(
                "candidate_prediction_agreement",
                predictions_agree,
                f"available_inputs={len(training_pairs)}",
            ),
        )
    )

    source, target = training_pairs[0]
    changed = _different_target(target)
    contradictory = training_pairs + ((source, changed),)
    one_cell = ((source, changed),) + training_pairs[1:]
    dimension = ((source, _dimension_target(target)),) + training_pairs[1:]
    unsupported = ((source, _unsupported_transform_target(target)),) + training_pairs[1:]
    gates.extend(
        (
            _gate(
                "hostile_contradictory_duplicate_pair",
                _hostile_rejected(candidate, contradictory),
                "duplicate source has contradictory target",
            ),
            _gate(
                "hostile_one_cell_target_corruption",
                _hostile_rejected(candidate, one_cell),
                "first target cell changed",
            ),
            _gate(
                "hostile_target_dimension_corruption",
                _hostile_rejected(candidate, dimension),
                "one target row appended",
            ),
            _gate(
                "hostile_unsupported_transform",
                _hostile_rejected(candidate, unsupported),
                "target rotated or dimension-changed",
            ),
        )
    )
    gates.append(
        _gate("hostile_selector_ambiguity", selector_ambiguity_rejected, "adapter supplied")
        if selector_ambiguity_rejected is not None
        else _inapplicable("hostile_selector_ambiguity", "candidate has no selector-hostile adapter")
    )
    gates.append(
        _gate("hostile_zero_policy_mutation", zero_policy_rejected, "adapter supplied")
        if zero_policy_rejected is not None
        else _inapplicable("hostile_zero_policy_mutation", "candidate has no zero-policy adapter")
    )

    required = tuple(gate for gate in gates if gate.disposition is not GateDisposition.INAPPLICABLE)
    eligible = bool(required) and all(gate.disposition is GateDisposition.PASS for gate in required)
    return ConfidenceRecord(candidate.identity, tuple(gates), eligible)
