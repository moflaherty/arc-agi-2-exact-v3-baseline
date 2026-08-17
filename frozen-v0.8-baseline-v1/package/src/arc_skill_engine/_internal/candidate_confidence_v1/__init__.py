"""Private, non-emitting candidate confidence kernel (Issue #1441)."""

from .kernel import assess_candidate, training_exact
from .model import (
    Candidate,
    ColorSemantics,
    ConfidenceRecord,
    GateDisposition,
    GateResult,
    ProposalDisposition,
)
from .search import search_candidates, search_family

__all__ = [
    "Candidate",
    "ColorSemantics",
    "ConfidenceRecord",
    "GateDisposition",
    "GateResult",
    "ProposalDisposition",
    "assess_candidate",
    "search_candidates",
    "search_family",
    "training_exact",
]
