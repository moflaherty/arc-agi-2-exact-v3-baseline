"""Private bounded search kernel; no public API or scientific authority."""

from .kernel import run_search
from .model import (
    CandidateProposal,
    CandidateResult,
    ExecutionEnvelope,
    SearchBudget,
    SearchOutcome,
    SearchStatus,
    TrainingPair,
)

__all__ = [
    "CandidateProposal",
    "CandidateResult",
    "ExecutionEnvelope",
    "SearchBudget",
    "SearchOutcome",
    "SearchStatus",
    "TrainingPair",
    "run_search",
]
