"""Conservative adjudication for frozen candidate replay."""

from __future__ import annotations

from dataclasses import dataclass

Grid = tuple[tuple[int, ...], ...]
Prediction = tuple[Grid, ...]


@dataclass(frozen=True, slots=True)
class UnionDecision:
    prediction: Prediction | None
    source: str | None
    conflict: bool


def adjudicate(
    production: Prediction | None,
    candidate: Prediction | None,
) -> UnionDecision:
    """Combine two inference surfaces without consulting expected outputs."""

    if production is not None and candidate is not None:
        if production == candidate:
            return UnionDecision(production, "agreement", False)
        return UnionDecision(None, None, True)
    if production is not None:
        return UnionDecision(production, "production", False)
    if candidate is not None:
        return UnionDecision(candidate, "candidate", False)
    return UnionDecision(None, None, False)
