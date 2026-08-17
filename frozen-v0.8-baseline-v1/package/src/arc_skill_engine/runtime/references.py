"""Opaque governed references for the internal symbolic runtime."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Hashable, Iterable, TypeAlias, TypeVar


class ReferenceRole(str, Enum):
    """Non-substitutable governed reference roles."""

    NOMINAL_IDENTITY = "nominal-identity"
    IMMUTABLE_REVISION = "immutable-revision"
    AUTHORITY = "authority"
    PRODUCER = "producer"
    SEMANTIC_SUBJECT = "semantic-subject"
    IMPLEMENTATION_SUBJECT = "implementation-subject"
    LOCKSET = "lockset"
    DEPENDENCY = "dependency"
    ENVIRONMENT_MANIFEST = "environment-manifest"
    EVIDENCE = "evidence"
    RESULT_INTEGRITY = "result-integrity"
    INVOCATION = "invocation"
    LINEAGE = "lineage"


class ResolutionState(str, Enum):
    """Fail-closed reference resolution states."""

    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    UNSUPPORTED = "unsupported"
    WITHDRAWN = "withdrawn"
    SUPERSEDED = "superseded"
    UNKNOWN = "unknown"
    INCOMPATIBLE = "incompatible"
    AMBIGUOUS_BINDING = "ambiguous-binding"
    MISSING_EVIDENCE = "missing-evidence"
    AUTHORITY_MISMATCH = "authority-mismatch"


@dataclass(frozen=True, slots=True)
class GovernedReference:
    """An opaque exact reference supplied by a governed authority.

    ``token`` and ``authority_token`` are intentionally uninterpreted. This
    implementation does not select a production identifier encoding.
    """

    role: ReferenceRole
    token: Hashable
    authority_token: Hashable
    resolution_state: ResolutionState = ResolutionState.RESOLVED

    def __post_init__(self) -> None:
        _require_hashable("token", self.token)
        _require_hashable("authority_token", self.authority_token)
        if self.token is None:
            raise ValueError("token must be an exact opaque value")
        if self.authority_token is None:
            raise ValueError("authority_token must be an exact opaque value")

    @property
    def is_resolved(self) -> bool:
        return self.resolution_state is ResolutionState.RESOLVED


@dataclass(frozen=True, slots=True)
class ExactSubjectReference:
    """Exact nominal identity and immutable revision pair."""

    identity: GovernedReference
    revision: GovernedReference

    def __post_init__(self) -> None:
        require_reference_role(self.identity, ReferenceRole.NOMINAL_IDENTITY, "identity")
        require_reference_role(self.revision, ReferenceRole.IMMUTABLE_REVISION, "revision")
        if not self.identity.is_resolved or not self.revision.is_resolved:
            raise ValueError("subject references must be exactly resolved")


ExactLineageReference: TypeAlias = GovernedReference | ExactSubjectReference
_ComposableReference = TypeVar("_ComposableReference", GovernedReference, ExactSubjectReference)


def require_reference_role(
    reference: GovernedReference,
    allowed: ReferenceRole | Iterable[ReferenceRole],
    name: str = "reference",
) -> None:
    """Require one exact non-substitutable role without interpreting its token.

    This historical helper intentionally retains its v0.1.0/v0.2.0 ``isinstance``
    behavior. Runtime v0.3.0 authority-bearing boundaries use the exact helpers
    below.
    """

    if not isinstance(reference, GovernedReference):
        raise TypeError(f"{name} must be a governed reference")
    roles = (allowed,) if isinstance(allowed, ReferenceRole) else tuple(allowed)
    if reference.role not in roles:
        expected = ", ".join(role.value for role in roles)
        raise ValueError(f"{name} must use one of these exact roles: {expected}")


def require_resolved_reference(
    reference: GovernedReference,
    allowed: ReferenceRole | Iterable[ReferenceRole],
    name: str = "reference",
) -> None:
    """Require both exact role and exact resolved state."""

    require_reference_role(reference, allowed, name)
    if not reference.is_resolved:
        raise ValueError(f"{name} must be exactly resolved")


def require_exact_resolved_reference(
    reference: object,
    allowed: ReferenceRole | tuple[ReferenceRole, ...],
    name: str = "reference",
) -> GovernedReference:
    """Require an exact concrete resolved governed reference for v0.3.0."""

    if type(reference) is not GovernedReference:
        raise TypeError(f"{name} must be an exact governed reference")
    roles = (allowed,) if type(allowed) is ReferenceRole else allowed
    if type(roles) is not tuple or any(type(role) is not ReferenceRole for role in roles):
        raise TypeError("allowed roles must be exact ReferenceRole values")
    try:
        role = reference.role
        token = reference.token
        authority_token = reference.authority_token
        resolution_state = reference.resolution_state
    except AttributeError as exc:
        raise TypeError(f"{name} is a malformed exact governed reference") from exc
    if type(role) is not ReferenceRole:
        raise TypeError(f"{name}.role must be an exact ReferenceRole")
    if type(resolution_state) is not ResolutionState:
        raise TypeError(f"{name}.resolution_state must be an exact ResolutionState")
    if token is None or authority_token is None:
        raise ValueError(f"{name} tokens must be exact opaque values")
    for field_name, value in (("token", token), ("authority_token", authority_token)):
        try:
            hash(value)
        except TypeError as exc:
            raise TypeError(f"{name}.{field_name} must be hashable and opaque") from exc
        except Exception as exc:
            raise ValueError(f"{name}.{field_name} hashing failed closed") from exc
    if role not in roles:
        expected = ", ".join(role.value for role in roles)
        raise ValueError(f"{name} must use one of these exact roles: {expected}")
    if resolution_state is not ResolutionState.RESOLVED:
        raise ValueError(f"{name} must be exactly resolved")
    return reference


def require_exact_subject_reference(
    subject: object, name: str = "subject"
) -> ExactSubjectReference:
    """Require an exact concrete subject retaining identity and revision."""

    if type(subject) is not ExactSubjectReference:
        raise TypeError(f"{name} must be an exact subject reference")
    try:
        identity = subject.identity
        revision = subject.revision
    except AttributeError as exc:
        raise TypeError(f"{name} is a malformed exact subject reference") from exc
    require_exact_resolved_reference(
        identity, ReferenceRole.NOMINAL_IDENTITY, f"{name}.identity"
    )
    require_exact_resolved_reference(
        revision, ReferenceRole.IMMUTABLE_REVISION, f"{name}.revision"
    )
    return subject


def require_exact_lineage_reference(
    reference: object, name: str = "lineage"
) -> ExactLineageReference:
    """Require one approved Runtime v0.3.0 exact lineage member."""

    if type(reference) is GovernedReference:
        return require_exact_resolved_reference(
            reference,
            (ReferenceRole.LINEAGE, ReferenceRole.EVIDENCE),
            name,
        )
    if type(reference) is ExactSubjectReference:
        return require_exact_subject_reference(reference, name)
    raise TypeError(f"{name} must be an exact lineage reference")


def compose_dependency_references(
    groups: tuple[tuple[GovernedReference, ...], ...],
) -> tuple[GovernedReference, ...]:
    """Compose validated dependency groups in stable first-occurrence order."""

    if type(groups) is not tuple:
        raise TypeError("dependency groups must be one exact outer tuple")
    for group_index, group in enumerate(groups):
        if type(group) is not tuple:
            raise TypeError(f"dependency group {group_index} must be an exact tuple")
        for member_index, member in enumerate(group):
            require_exact_resolved_reference(
                member,
                (ReferenceRole.LOCKSET, ReferenceRole.DEPENDENCY),
                f"dependency group {group_index} member {member_index}",
            )
    return _stable_first_occurrence(groups)


def compose_lineage_references(
    groups: tuple[tuple[ExactLineageReference, ...], ...],
) -> tuple[ExactLineageReference, ...]:
    """Compose validated lineage groups in stable first-occurrence order."""

    if type(groups) is not tuple:
        raise TypeError("lineage groups must be one exact outer tuple")
    for group_index, group in enumerate(groups):
        if type(group) is not tuple:
            raise TypeError(f"lineage group {group_index} must be an exact tuple")
        for member_index, member in enumerate(group):
            require_exact_lineage_reference(
                member, f"lineage group {group_index} member {member_index}"
            )
    return _stable_first_occurrence(groups)


def _stable_first_occurrence(
    groups: tuple[tuple[_ComposableReference, ...], ...],
) -> tuple[_ComposableReference, ...]:
    """Mechanically flatten and exact-deduplicate already validated groups."""

    result: list[_ComposableReference] = []
    for group in groups:
        for candidate in group:
            try:
                duplicate = any(candidate == prior for prior in result)
            except Exception as exc:
                raise ValueError("reference equality failed closed") from exc
            if not duplicate:
                result.append(candidate)
    return tuple(result)


def _require_hashable(name: str, value: object) -> None:
    try:
        hash(value)
    except TypeError as exc:
        raise TypeError(f"{name} must be hashable and opaque") from exc
