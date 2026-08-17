"""Fail-closed governed color binding for Runtime v0.3.0."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Hashable, Protocol

from .outcomes import Failure, Outcome, OutcomeCategory
from .references import (
    ExactLineageReference,
    ExactSubjectReference,
    GovernedReference,
    ReferenceRole,
    require_exact_lineage_reference,
    require_exact_resolved_reference,
    require_exact_subject_reference,
)

RUNTIME_V0_3_0 = "v0.3.0"


@dataclass(frozen=True, slots=True)
class ColorBindingDerivationRecord:
    reference: ExactSubjectReference
    semantic_subject: ExactSubjectReference
    implementation_subject: ExactSubjectReference
    token: Hashable
    color_subject: ExactSubjectReference
    output: ExactSubjectReference
    dependencies: tuple[GovernedReference, ...]
    environment: tuple[GovernedReference, ...]
    producer: GovernedReference
    authority: GovernedReference
    limitations: tuple[str, ...] = ()
    omissions: tuple[str, ...] = ()
    lineage: tuple[ExactLineageReference, ...] = ()
    runtime_revision: str = RUNTIME_V0_3_0

    def __post_init__(self) -> None:
        _validate_derivation(self)


@dataclass(frozen=True, slots=True)
class ColorBindingProvenanceRecord:
    reference: ExactSubjectReference
    derivation: ExactSubjectReference
    invocation: GovernedReference | None
    result_integrity: GovernedReference
    producer: GovernedReference
    authority: GovernedReference
    limitations: tuple[str, ...] = ()
    omissions: tuple[str, ...] = ()
    lineage: tuple[ExactLineageReference, ...] = ()
    runtime_revision: str = RUNTIME_V0_3_0

    def __post_init__(self) -> None:
        _validate_provenance(self)


@dataclass(frozen=True, slots=True)
class ColorBindingEvidence:
    derivation: ColorBindingDerivationRecord
    provenance: ColorBindingProvenanceRecord

    def __post_init__(self) -> None:
        if type(self.derivation) is not ColorBindingDerivationRecord:
            raise TypeError("binding derivation must be exact")
        if type(self.provenance) is not ColorBindingProvenanceRecord:
            raise TypeError("binding provenance must be exact")
        try:
            linked = self.provenance.derivation == self.derivation.reference
        except Exception as exc:
            raise ValueError("binding evidence linkage equality failed closed") from exc
        if not linked:
            raise ValueError("binding provenance must point to the exact derivation")
        if self.provenance.runtime_revision != self.derivation.runtime_revision:
            raise ValueError("binding evidence revisions must match exactly")


@dataclass(frozen=True, slots=True)
class ColorBindingRecord:
    reference: ExactSubjectReference
    token: Hashable
    color_subject: ExactSubjectReference
    evidence: ColorBindingEvidence
    runtime_revision: str = RUNTIME_V0_3_0

    def __post_init__(self) -> None:
        _token(self.token)
        require_exact_subject_reference(self.reference, "binding reference")
        require_exact_subject_reference(self.color_subject, "color subject")
        if type(self.evidence) is not ColorBindingEvidence:
            raise TypeError("binding evidence must be exact")
        if self.runtime_revision != RUNTIME_V0_3_0:
            raise ValueError("unsupported color-binding runtime revision")
        try:
            output_matches = self.evidence.derivation.output == self.reference
        except Exception as exc:
            raise ValueError("binding output equality failed closed") from exc
        if not output_matches:
            raise ValueError("binding derivation output must be the binding-record subject")


class ColorBindingAuthority(Protocol):
    """Injected authority returning a complete binding or governed failure."""

    def bind(
        self,
        *,
        token: Hashable,
        color_subject: ExactSubjectReference,
        semantic_subject: ExactSubjectReference,
        implementation_subject: ExactSubjectReference,
        supported_color_revisions: tuple[GovernedReference, ...],
        expected_color_domain_authority: GovernedReference,
        dependencies: tuple[GovernedReference, ...],
        environment: tuple[GovernedReference, ...],
        invocation: GovernedReference | None,
        expected_producer: GovernedReference,
        expected_evidence_authority: GovernedReference,
        expected_result_integrity: GovernedReference,
        limitations: tuple[str, ...],
        omissions: tuple[str, ...],
        lineage: tuple[ExactLineageReference, ...],
    ) -> Outcome[ColorBindingRecord]: ...


def bind_exact_color(
    authority: ColorBindingAuthority,
    *,
    token: Hashable,
    color_subject: ExactSubjectReference,
    semantic_subject: ExactSubjectReference,
    implementation_subject: ExactSubjectReference,
    supported_color_revisions: tuple[GovernedReference, ...],
    expected_color_domain_authority: GovernedReference,
    dependencies: tuple[GovernedReference, ...],
    environment: tuple[GovernedReference, ...],
    invocation: GovernedReference | None,
    expected_producer: GovernedReference,
    expected_evidence_authority: GovernedReference,
    expected_result_integrity: GovernedReference,
    limitations: tuple[str, ...] = (),
    omissions: tuple[str, ...] = (),
    lineage: tuple[ExactLineageReference, ...] = (),
) -> Outcome[ColorBindingRecord]:
    """Validate the request, invoke the authority, and revalidate its result."""

    request = locals().copy()
    request.pop("authority")
    failure = _validate_request(request)
    if failure is not None:
        return failure
    try:
        candidate = authority.bind(**request)
    except MemoryError:
        return Outcome.failed(
            OutcomeCategory.OPERATIONAL_FAILURE,
            "color-binding authority exhausted available resources",
        )
    except Exception:
        return Outcome.failed(
            OutcomeCategory.IMPLEMENTATION_ERROR,
            "color-binding authority raised an unexpected defect",
        )
    return _validate_outcome(candidate, request)


def validate_color_binding_record(record: object) -> Outcome[None]:
    """Validate the intrinsic structure and cross-record agreement."""

    try:
        if type(record) is not ColorBindingRecord:
            return _bad("binding record must be exact")
        require_exact_subject_reference(record.reference, "binding reference")
        _token(record.token)
        require_exact_subject_reference(record.color_subject, "color subject")
        if record.runtime_revision != RUNTIME_V0_3_0:
            return _bad("binding record is not revision v0.3.0")
        if type(record.evidence) is not ColorBindingEvidence:
            return _bad("binding evidence must be exact")
        derivation, provenance = record.evidence.derivation, record.evidence.provenance
        if type(derivation) is not ColorBindingDerivationRecord:
            return _bad("binding derivation must be exact")
        if type(provenance) is not ColorBindingProvenanceRecord:
            return _bad("binding provenance must be exact")
        _validate_derivation(derivation)
        _validate_provenance(provenance)
        checks = (
            (derivation.token, record.token, "derivation token"),
            (derivation.color_subject, record.color_subject, "derivation color subject"),
            (derivation.output, record.reference, "derivation output"),
            (provenance.derivation, derivation.reference, "provenance linkage"),
            (provenance.producer, derivation.producer, "producer agreement"),
            (provenance.authority, derivation.authority, "authority agreement"),
            (provenance.limitations, derivation.limitations, "limitations agreement"),
            (provenance.omissions, derivation.omissions, "omissions agreement"),
            (provenance.lineage, derivation.lineage, "lineage agreement"),
        )
        for actual, expected, name in checks:
            if actual != expected:
                return _bad(f"wrong {name}")
        freshness = _fresh(
            record.reference,
            derivation.reference,
            provenance.reference,
            record.color_subject,
            derivation.semantic_subject,
            derivation.implementation_subject,
        )
        return freshness or Outcome.success()
    except Exception as exc:
        return Outcome.failed(
            OutcomeCategory.CONFORMANCE_FAILURE,
            "binding record is malformed",
            details={"error": exc},
        )


def _validate_request(request: dict[str, object]) -> Outcome[ColorBindingRecord] | None:
    try:
        _token(request["token"])
        color = require_exact_subject_reference(request["color_subject"], "color_subject")
        require_exact_subject_reference(request["semantic_subject"], "semantic_subject")
        require_exact_subject_reference(
            request["implementation_subject"], "implementation_subject"
        )
        revisions = request["supported_color_revisions"]
        if type(revisions) is not tuple:
            raise TypeError("supported_color_revisions must be an exact tuple")
        for index, revision in enumerate(revisions):
            require_exact_resolved_reference(
                revision,
                ReferenceRole.IMMUTABLE_REVISION,
                f"supported_color_revisions[{index}]",
            )
        domain = require_exact_resolved_reference(
            request["expected_color_domain_authority"],
            ReferenceRole.AUTHORITY,
            "expected_color_domain_authority",
        )
        if color.identity.authority_token != domain.token:
            return _invoke("color identity authority mismatch")
        if color.revision.authority_token != domain.token:
            return _invoke("color revision authority mismatch")
        if any(revision.authority_token != domain.token for revision in revisions):
            return _invoke("supported revision authority mismatch")
        if not any(color.revision == revision for revision in revisions):
            return Outcome.failed(
                OutcomeCategory.STATIC_INVALIDITY, "unsupported color revision"
            )
        _refs(
            "dependencies",
            request["dependencies"],
            (ReferenceRole.LOCKSET, ReferenceRole.DEPENDENCY),
        )
        _refs("environment", request["environment"], ReferenceRole.ENVIRONMENT_MANIFEST)
        if request["invocation"] is not None:
            require_exact_resolved_reference(
                request["invocation"], ReferenceRole.INVOCATION, "invocation"
            )
        require_exact_resolved_reference(
            request["expected_producer"], ReferenceRole.PRODUCER, "expected_producer"
        )
        require_exact_resolved_reference(
            request["expected_evidence_authority"],
            ReferenceRole.AUTHORITY,
            "expected_evidence_authority",
        )
        require_exact_resolved_reference(
            request["expected_result_integrity"],
            (ReferenceRole.RESULT_INTEGRITY, ReferenceRole.EVIDENCE),
            "expected_result_integrity",
        )
        _texts("limitations", request["limitations"])
        _texts("omissions", request["omissions"])
        _lineage("lineage", request["lineage"])
    except TypeError as exc:
        return Outcome.failed(
            OutcomeCategory.STATIC_INVALIDITY,
            "color-binding request has malformed exact types",
            details={"error": exc},
        )
    except ValueError as exc:
        category = (
            OutcomeCategory.INVOCATION_FAILURE
            if "exactly resolved" in str(exc)
            else OutcomeCategory.STATIC_INVALIDITY
        )
        return Outcome.failed(
            category, "color-binding request is invalid", details={"error": exc}
        )
    except Exception as exc:
        return Outcome.failed(
            OutcomeCategory.STATIC_INVALIDITY,
            "color-binding request opaque-value operation failed closed",
            details={"error": exc},
        )
    return None


def _validate_outcome(
    candidate: object, expected: dict[str, object]
) -> Outcome[ColorBindingRecord]:
    if type(candidate) is not Outcome:
        return _bad("authority did not return an exact Outcome")
    try:
        if type(candidate.category) is not OutcomeCategory:
            return _bad("malformed outcome category")
        if candidate.category is not OutcomeCategory.SUCCESS:
            if candidate.value is not None or type(candidate.failure) is not Failure:
                return _bad("malformed failed outcome")
            failure = candidate.failure
            if type(failure.category) is not OutcomeCategory:
                return _bad("malformed failure category")
            if failure.category is not candidate.category:
                return _bad("outcome and failure categories disagree")
            if type(failure.message) is not str or not failure.message:
                return _bad("malformed failure message")
            if type(failure.details) is not tuple or any(
                type(item) is not tuple
                or len(item) != 2
                or type(item[0]) is not str
                or type(item[1]) is not str
                for item in failure.details
            ):
                return _bad("malformed failure details")
            return candidate
        if candidate.failure is not None:
            return _bad("successful outcome contains failure evidence")
        if type(candidate.value) is not ColorBindingRecord:
            return _bad("successful outcome lacks an exact binding record")
        record = candidate.value
        intrinsic = validate_color_binding_record(record)
        if not intrinsic.is_success:
            return _bad("successful binding failed intrinsic validation")
        derivation, provenance = record.evidence.derivation, record.evidence.provenance
        checks = (
            (record.token, expected["token"], "token"),
            (record.color_subject, expected["color_subject"], "color subject"),
            (derivation.semantic_subject, expected["semantic_subject"], "semantic subject"),
            (
                derivation.implementation_subject,
                expected["implementation_subject"],
                "implementation subject",
            ),
            (derivation.dependencies, expected["dependencies"], "dependencies"),
            (derivation.environment, expected["environment"], "environment"),
            (derivation.producer, expected["expected_producer"], "derivation producer"),
            (provenance.producer, expected["expected_producer"], "provenance producer"),
            (
                derivation.authority,
                expected["expected_evidence_authority"],
                "derivation authority",
            ),
            (
                provenance.authority,
                expected["expected_evidence_authority"],
                "provenance authority",
            ),
            (provenance.invocation, expected["invocation"], "invocation"),
            (
                provenance.result_integrity,
                expected["expected_result_integrity"],
                "result integrity",
            ),
            (derivation.limitations, expected["limitations"], "derivation limitations"),
            (provenance.limitations, expected["limitations"], "provenance limitations"),
            (derivation.omissions, expected["omissions"], "derivation omissions"),
            (provenance.omissions, expected["omissions"], "provenance omissions"),
            (derivation.lineage, expected["lineage"], "derivation lineage"),
            (provenance.lineage, expected["lineage"], "provenance lineage"),
        )
        for actual, wanted, name in checks:
            if actual != wanted:
                return _bad(f"wrong returned {name}")
        return candidate
    except Exception as exc:
        return Outcome.failed(
            OutcomeCategory.CONFORMANCE_FAILURE,
            "color-binding outcome is malformed",
            details={"error": exc},
        )


def _validate_derivation(record: ColorBindingDerivationRecord) -> None:
    for name in (
        "reference",
        "semantic_subject",
        "implementation_subject",
        "color_subject",
        "output",
    ):
        require_exact_subject_reference(getattr(record, name), name)
    _token(record.token)
    _refs(
        "dependencies",
        record.dependencies,
        (ReferenceRole.LOCKSET, ReferenceRole.DEPENDENCY),
    )
    _refs("environment", record.environment, ReferenceRole.ENVIRONMENT_MANIFEST)
    require_exact_resolved_reference(record.producer, ReferenceRole.PRODUCER, "producer")
    require_exact_resolved_reference(record.authority, ReferenceRole.AUTHORITY, "authority")
    _texts("limitations", record.limitations)
    _texts("omissions", record.omissions)
    _lineage("lineage", record.lineage)
    if record.runtime_revision != RUNTIME_V0_3_0:
        raise ValueError("unsupported color-binding derivation revision")


def _validate_provenance(record: ColorBindingProvenanceRecord) -> None:
    require_exact_subject_reference(record.reference, "reference")
    require_exact_subject_reference(record.derivation, "derivation")
    if record.invocation is not None:
        require_exact_resolved_reference(record.invocation, ReferenceRole.INVOCATION, "invocation")
    require_exact_resolved_reference(
        record.result_integrity,
        (ReferenceRole.RESULT_INTEGRITY, ReferenceRole.EVIDENCE),
        "result_integrity",
    )
    require_exact_resolved_reference(record.producer, ReferenceRole.PRODUCER, "producer")
    require_exact_resolved_reference(record.authority, ReferenceRole.AUTHORITY, "authority")
    _texts("limitations", record.limitations)
    _texts("omissions", record.omissions)
    _lineage("lineage", record.lineage)
    if record.runtime_revision != RUNTIME_V0_3_0:
        raise ValueError("unsupported color-binding provenance revision")


def _refs(
    name: str,
    values: object,
    roles: ReferenceRole | tuple[ReferenceRole, ...],
) -> None:
    if type(values) is not tuple:
        raise TypeError(f"{name} must be an exact tuple")
    for index, value in enumerate(values):
        require_exact_resolved_reference(value, roles, f"{name}[{index}]")


def _lineage(name: str, values: object) -> None:
    if type(values) is not tuple:
        raise TypeError(f"{name} must be an exact tuple")
    for index, value in enumerate(values):
        require_exact_lineage_reference(value, f"{name}[{index}]")


def _texts(name: str, values: object) -> None:
    if type(values) is not tuple or any(type(value) is not str for value in values):
        raise TypeError(f"{name} must be an exact tuple of strings")


def _fresh(
    binding: ExactSubjectReference,
    derivation: ExactSubjectReference,
    provenance: ExactSubjectReference,
    color: ExactSubjectReference,
    semantic: ExactSubjectReference,
    implementation: ExactSubjectReference,
) -> Outcome[None] | None:
    generated = (binding.identity, derivation.identity, provenance.identity)
    if any(
        generated[left] == generated[right]
        for left in range(3)
        for right in range(left)
    ):
        return _bad("generated binding identities must be pairwise distinct")
    protected = (color.identity, semantic.identity, implementation.identity)
    if any(candidate == existing for candidate in generated for existing in protected):
        return _bad("generated binding identity reuses a request identity")
    return None


def _token(token: object) -> None:
    if token is None:
        raise ValueError("color token must be exact")
    try:
        hash(token)
    except TypeError as exc:
        raise TypeError("color token must be hashable and opaque") from exc
    except Exception as exc:
        raise ValueError("color token hashing failed closed") from exc


def _bad(message: str) -> Outcome:
    return Outcome.failed(OutcomeCategory.CONFORMANCE_FAILURE, message)


def _invoke(message: str) -> Outcome:
    return Outcome.failed(OutcomeCategory.INVOCATION_FAILURE, message)
