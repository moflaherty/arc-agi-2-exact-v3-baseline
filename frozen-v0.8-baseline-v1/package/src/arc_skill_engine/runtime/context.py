"""Exact epistemic and hypothesis-scope runtime values."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .references import GovernedReference, ReferenceRole


class EpistemicClass(str, Enum):
    OBSERVATION = "observation"
    DERIVED_OBSERVATION = "derived-observation"
    HYPOTHESIS = "hypothesis"
    ASSESSMENT = "assessment"


@dataclass(frozen=True, slots=True)
class HypothesisScope:
    reference: GovernedReference

    def __post_init__(self) -> None:
        if self.reference.role is not ReferenceRole.NOMINAL_IDENTITY:
            raise ValueError("hypothesis scope must use a nominal identity reference")
        if not self.reference.is_resolved:
            raise ValueError("hypothesis scope must be exactly resolved")


@dataclass(frozen=True, slots=True)
class EpistemicContext:
    epistemic_class: EpistemicClass
    hypothesis_scope: HypothesisScope | None = None

    def __post_init__(self) -> None:
        if type(self.epistemic_class) is not EpistemicClass:
            raise TypeError("epistemic_class must be one exact EpistemicClass value")
        if self.epistemic_class is EpistemicClass.HYPOTHESIS:
            if self.hypothesis_scope is None:
                raise ValueError("hypothesis context requires an explicit exact scope")
        elif self.hypothesis_scope is not None:
            raise ValueError("only hypothesis context may carry a hypothesis scope")


def contexts_are_exactly_compatible(
    left: EpistemicContext, right: EpistemicContext
) -> bool:
    """Return exact compatibility without merge, promotion, or inference."""

    return left == right


def derive_output_context(context: EpistemicContext) -> EpistemicContext:
    """Derive the exact output context selected by the protected v0.2 decision."""

    if not isinstance(context, EpistemicContext):
        raise TypeError("context must be one exact epistemic context")
    if context.epistemic_class in (
        EpistemicClass.OBSERVATION,
        EpistemicClass.DERIVED_OBSERVATION,
    ):
        return EpistemicContext(EpistemicClass.DERIVED_OBSERVATION)
    if context.epistemic_class is EpistemicClass.HYPOTHESIS:
        return context
    raise ValueError("assessment context is outside grid/mask transformation semantics")
