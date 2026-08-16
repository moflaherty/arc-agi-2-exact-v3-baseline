"""Private integrated solver episode; no public API or hosted-model execution."""

from .episode import (
    CandidateRecord,
    EpisodeBudget,
    EpisodeOutcome,
    EpisodeStatus,
    FallbackRequest,
    load_development_candidates,
    solve_episode,
)
from .dedup_invariant_fallback import (
    DedupInvariantBudget,
    solve_episode_with_dedup_invariant_fallback,
)

__all__ = [
    "CandidateRecord",
    "EpisodeBudget",
    "EpisodeOutcome",
    "EpisodeStatus",
    "FallbackRequest",
    "load_development_candidates",
    "solve_episode",
    "DedupInvariantBudget",
    "solve_episode_with_dedup_invariant_fallback",
]
