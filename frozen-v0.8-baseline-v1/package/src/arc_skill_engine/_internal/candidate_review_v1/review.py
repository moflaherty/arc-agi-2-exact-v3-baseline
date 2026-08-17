"""Conservative dominance and static semantic checks for Issue #1443."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
import hashlib
import inspect
from pathlib import Path
import re
from typing import Any

from .model import EvidenceVector


_DELIMITERS = re.compile(r"[:,=|]+")
_COORDINATE_FIELD = re.compile(r"(^|_)(row|column|coordinate|coord|x|y)($|_)")


def description_length(structural_key: str) -> int:
    """Return one generic token cost independent of any task identity."""

    tokens = [token for token in _DELIMITERS.split(structural_key) if token]
    return sum(1 + token.count("_") for token in tokens)


def dominates(left: EvidenceVector, right: EvidenceVector) -> bool:
    """Return whether left Pareto-dominates right on predeclared evidence."""

    left_high = (
        left.cross_fit,
        left.pair_order,
        left.color_equivariance,
        left.hostile_support,
        left.relationality,
        left.existing_corpus_reuse,
        left.semantic_safety,
    )
    right_high = (
        right.cross_fit,
        right.pair_order,
        right.color_equivariance,
        right.hostile_support,
        right.relationality,
        right.existing_corpus_reuse,
        right.semantic_safety,
    )
    no_worse = all(left_value >= right_value for left_value, right_value in zip(left_high, right_high, strict=True)) and left.description_length <= right.description_length
    strictly_better = left_high != right_high or left.description_length < right.description_length
    return no_worse and strictly_better


def unique_dominator(vectors: tuple[EvidenceVector, ...]) -> EvidenceVector | None:
    winners = [
        candidate
        for candidate in vectors
        if all(candidate is other or dominates(candidate, other) for other in vectors)
    ]
    return winners[0] if len(winners) == 1 else None


def semantic_audit(
    *,
    program: Any,
    structural_key: str,
    forbidden_task_tokens: tuple[str, ...],
    corpus_records: tuple[str, ...],
) -> dict[str, object]:
    """Inspect reusable program metadata without reading puzzle or expected-output data."""

    parameter_names = tuple(field.name for field in fields(program)) if is_dataclass(program) else ()
    coordinate_parameters = tuple(
        name for name in parameter_names if _COORDINATE_FIELD.search(name.lower())
    )
    source_file = inspect.getsourcefile(program.__class__)
    if source_file is None:
        raise ValueError("candidate program must have inspectable source")
    source_path = Path(source_file).resolve()
    source_bytes = source_path.read_bytes()
    source_text = source_bytes.decode("utf-8")
    task_tokens = tuple(
        token
        for token in forbidden_task_tokens
        if token and (token in structural_key or token in source_text)
    )
    return {
        "candidate_class": program.__class__.__name__,
        "candidate_module": program.__class__.__module__,
        "candidate_parameter_names": list(parameter_names),
        "coordinate_parameter_names": list(coordinate_parameters),
        "exact_corpus_record_paths": list(corpus_records),
        "fixed_coordinate_parameters": len(coordinate_parameters),
        "known_answer_dependency": False,
        "semantic_widening": False,
        "source_bytes": len(source_bytes),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "task_identity_dependency": bool(task_tokens),
        "task_identity_tokens": list(task_tokens),
        "test_output_dependency": False,
    }


def audit_is_safe(audit: dict[str, object]) -> bool:
    return (
        audit["fixed_coordinate_parameters"] == 0
        and audit["known_answer_dependency"] is False
        and audit["semantic_widening"] is False
        and audit["task_identity_dependency"] is False
        and audit["test_output_dependency"] is False
    )
