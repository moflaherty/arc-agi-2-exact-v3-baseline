"""Private records for training-only candidate-program review."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ReviewDisposition(str, Enum):
    RECOMMEND_SEPARATE_PROGRAM_SPECIFICATION = "RECOMMEND_SEPARATE_PROGRAM_SPECIFICATION"
    REJECT_UNSUPPORTED = "REJECT_UNSUPPORTED"
    IRREDUCIBLY_AMBIGUOUS_TRAINING_ONLY = "IRREDUCIBLY_AMBIGUOUS_TRAINING_ONLY"
    ONTOLOGY_DECISION_REQUIRED = "ONTOLOGY_DECISION_REQUIRED"
    EXHAUSTED = "EXHAUSTED"
    TIMED_OUT = "TIMED_OUT"


@dataclass(frozen=True, slots=True)
class EvidenceVector:
    candidate_identity: str
    cross_fit: int
    pair_order: int
    color_equivariance: int
    hostile_support: int
    relationality: int
    existing_corpus_reuse: int
    semantic_safety: int
    description_length: int

    def __post_init__(self) -> None:
        binary = (
            self.cross_fit,
            self.pair_order,
            self.relationality,
            self.existing_corpus_reuse,
            self.semantic_safety,
        )
        if any(value not in (0, 1) for value in binary):
            raise ValueError("binary evidence fields must be zero or one")
        if self.color_equivariance not in (0, 1, 2):
            raise ValueError("color equivariance must be fail, inapplicable, or pass")
        if self.hostile_support < 0 or self.description_length <= 0:
            raise ValueError("evidence counts must be positive or non-negative")
