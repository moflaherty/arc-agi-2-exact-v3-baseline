"""Complete immutable symbolic runtime values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Hashable, Iterable, Sequence

from .color_binding import ColorBindingRecord, validate_color_binding_record
from .context import EpistemicContext
from .geometry import CoordinateFrame, Extent
from .references import (
    ExactSubjectReference,
    GovernedReference,
    ReferenceRole,
    require_exact_resolved_reference,
    require_exact_subject_reference,
    require_resolved_reference,
)

RUNTIME_V0_1_0 = "v0.1.0"
RUNTIME_V0_2_0 = "v0.2.0"
RUNTIME_V0_3_0 = "v0.3.0"


@dataclass(frozen=True, slots=True)
class ExactColor:
    """Exact discrete color token under one explicit runtime revision."""

    token: Hashable
    subject: ExactSubjectReference | None = None
    runtime_revision: str = RUNTIME_V0_1_0
    binding_record: ColorBindingRecord | None = None

    def __post_init__(self) -> None:
        if self.token is None:
            raise ValueError("color token must be exact")
        try:
            hash(self.token)
        except TypeError as exc:
            raise TypeError("color token must be hashable and exact") from exc
        if self.runtime_revision == RUNTIME_V0_3_0:
            if type(self.subject) is not ExactSubjectReference:
                raise TypeError("v0.3.0 color requires one exact governed subject")
            if type(self.binding_record) is not ColorBindingRecord:
                raise TypeError("v0.3.0 color requires one exact binding record")
            validation = validate_color_binding_record(self.binding_record)
            if not validation.is_success:
                raise ValueError("v0.3.0 color requires a complete valid binding record")
            try:
                token_matches = self.token == self.binding_record.token
                subject_matches = self.subject == self.binding_record.color_subject
            except Exception as exc:
                raise ValueError("v0.3.0 color equality failed closed") from exc
            if not token_matches:
                raise ValueError("v0.3.0 color token must match its exact binding record")
            if not subject_matches:
                raise ValueError("v0.3.0 color subject must match its exact binding record")
        elif self.runtime_revision == RUNTIME_V0_2_0:
            if not isinstance(self.subject, ExactSubjectReference):
                raise TypeError("v0.2.0 color requires one exact governed subject")
            if self.binding_record is not None:
                raise ValueError("v0.2.0 color cannot retain a v0.3.0 binding record")
        elif self.runtime_revision == RUNTIME_V0_1_0:
            if self.subject is not None:
                raise ValueError("v0.1.0 color cannot be silently reinterpreted as v0.2.0")
            if self.binding_record is not None:
                raise ValueError("v0.1.0 color cannot retain a v0.3.0 binding record")
        else:
            raise ValueError("unsupported exact-color runtime revision")


EvidenceReference = GovernedReference | ExactSubjectReference


@dataclass(frozen=True, slots=True)
class GridValue:
    reference: ExactSubjectReference
    extent: Extent
    frame: CoordinateFrame
    context: EpistemicContext
    cells: tuple[tuple[ExactColor, ...], ...]
    derivation_reference: EvidenceReference
    provenance_reference: EvidenceReference
    dependencies: tuple[GovernedReference, ...] = ()
    runtime_revision: str = RUNTIME_V0_1_0

    def __post_init__(self) -> None:
        if type(self.cells) is not tuple or any(type(row) is not tuple for row in self.cells):
            raise TypeError("grid retained storage must be tuple-backed and immutable")
        if type(self.dependencies) is not tuple:
            raise TypeError("grid dependencies must be an immutable tuple")
        if self.frame.extent != self.extent:
            raise ValueError("grid extent must exactly match its frame extent")
        if self.runtime_revision not in (RUNTIME_V0_1_0, RUNTIME_V0_2_0, RUNTIME_V0_3_0):
            raise ValueError("unsupported grid runtime revision")
        _validate_grid_cells(self.cells, self.extent, self.runtime_revision)
        _require_evidence_reference(
            self.derivation_reference, "derivation_reference", self.runtime_revision
        )
        _require_evidence_reference(
            self.provenance_reference, "provenance_reference", self.runtime_revision
        )
        _validate_dependencies(self.dependencies, self.runtime_revision)

    def color_at(self, row: int, col: int) -> ExactColor:
        row = _exact_coordinate("row", row)
        col = _exact_coordinate("col", col)
        if not (0 <= row < self.extent.height):
            raise ValueError("grid row is outside the declared coordinate domain")
        if not (0 <= col < self.extent.width):
            raise ValueError("grid column is outside the declared coordinate domain")
        return self.cells[row][col]

    @classmethod
    def create(
        cls,
        *,
        reference: ExactSubjectReference,
        frame: CoordinateFrame,
        context: EpistemicContext,
        cells: Sequence[Sequence[ExactColor]],
        derivation_reference: EvidenceReference,
        provenance_reference: EvidenceReference,
        dependencies: Iterable[GovernedReference] = (),
        runtime_revision: str = RUNTIME_V0_1_0,
    ) -> GridValue:
        frozen = tuple(tuple(row) for row in cells)
        extent = Extent(len(frozen), len(frozen[0]) if frozen else 0)
        return cls(
            reference=reference,
            extent=extent,
            frame=frame,
            context=context,
            cells=frozen,
            derivation_reference=derivation_reference,
            provenance_reference=provenance_reference,
            dependencies=tuple(dependencies),
            runtime_revision=runtime_revision,
        )


@dataclass(frozen=True, slots=True)
class MaskValue:
    reference: ExactSubjectReference
    extent: Extent
    frame: CoordinateFrame
    context: EpistemicContext
    cells: tuple[tuple[bool, ...], ...]
    derivation_reference: EvidenceReference
    provenance_reference: EvidenceReference
    dependencies: tuple[GovernedReference, ...] = ()
    runtime_revision: str = RUNTIME_V0_1_0

    def __post_init__(self) -> None:
        if type(self.cells) is not tuple or any(type(row) is not tuple for row in self.cells):
            raise TypeError("mask retained storage must be tuple-backed and immutable")
        if type(self.dependencies) is not tuple:
            raise TypeError("mask dependencies must be an immutable tuple")
        if self.frame.extent != self.extent:
            raise ValueError("mask extent must exactly match its frame extent")
        if self.runtime_revision not in (RUNTIME_V0_1_0, RUNTIME_V0_2_0, RUNTIME_V0_3_0):
            raise ValueError("unsupported mask runtime revision")
        if len(self.cells) != self.extent.height:
            raise ValueError("mask must contain every row")
        for row in self.cells:
            if len(row) != self.extent.width:
                raise ValueError("mask must contain every column")
            if any(type(value) is not bool for value in row):
                raise TypeError("mask membership values must be exact booleans")
        _require_evidence_reference(
            self.derivation_reference, "derivation_reference", self.runtime_revision
        )
        _require_evidence_reference(
            self.provenance_reference, "provenance_reference", self.runtime_revision
        )
        _validate_dependencies(self.dependencies, self.runtime_revision)

    def selected_at(self, row: int, col: int) -> bool:
        row = _exact_coordinate("row", row)
        col = _exact_coordinate("col", col)
        if not (0 <= row < self.extent.height):
            raise ValueError("mask row is outside the declared coordinate domain")
        if not (0 <= col < self.extent.width):
            raise ValueError("mask column is outside the declared coordinate domain")
        return self.cells[row][col]

    @classmethod
    def create(
        cls,
        *,
        reference: ExactSubjectReference,
        frame: CoordinateFrame,
        context: EpistemicContext,
        cells: Sequence[Sequence[bool]],
        derivation_reference: EvidenceReference,
        provenance_reference: EvidenceReference,
        dependencies: Iterable[GovernedReference] = (),
        runtime_revision: str = RUNTIME_V0_1_0,
    ) -> MaskValue:
        frozen = tuple(tuple(row) for row in cells)
        extent = Extent(len(frozen), len(frozen[0]) if frozen else 0)
        return cls(
            reference=reference,
            extent=extent,
            frame=frame,
            context=context,
            cells=frozen,
            derivation_reference=derivation_reference,
            provenance_reference=provenance_reference,
            dependencies=tuple(dependencies),
            runtime_revision=runtime_revision,
        )


def _validate_grid_cells(
    cells: tuple[tuple[ExactColor, ...], ...], extent: Extent, runtime_revision: str
) -> None:
    if len(cells) != extent.height:
        raise ValueError("grid must contain every row")
    for row in cells:
        if len(row) != extent.width:
            raise ValueError("grid must contain every column")
        if any(not isinstance(value, ExactColor) for value in row):
            raise TypeError("grid cells must contain exact color values")
        if runtime_revision == RUNTIME_V0_2_0 and any(
            value.runtime_revision != RUNTIME_V0_2_0 for value in row
        ):
            raise ValueError("v0.2.0 grid requires only v0.2.0 exact colors")
        if runtime_revision == RUNTIME_V0_3_0:
            for value in row:
                if type(value) is not ExactColor or value.runtime_revision != RUNTIME_V0_3_0:
                    raise ValueError("v0.3.0 grid requires only exact v0.3.0 colors")
                if type(value.subject) is not ExactSubjectReference:
                    raise TypeError("v0.3.0 grid color lacks an exact subject")
                if type(value.binding_record) is not ColorBindingRecord:
                    raise TypeError("v0.3.0 grid color lacks an exact binding record")
                binding = validate_color_binding_record(value.binding_record)
                if not binding.is_success:
                    raise ValueError("v0.3.0 grid color has an invalid binding record")
                try:
                    agrees = (
                        value.token == value.binding_record.token
                        and value.subject == value.binding_record.color_subject
                    )
                except Exception as exc:
                    raise ValueError("v0.3.0 grid color equality failed closed") from exc
                if not agrees:
                    raise ValueError("v0.3.0 grid color disagrees with its binding record")


def _require_evidence_reference(
    reference: EvidenceReference, name: str, runtime_revision: str
) -> None:
    if runtime_revision == RUNTIME_V0_3_0:
        require_exact_subject_reference(reference, f"v0.3.0 {name}")
        return
    if runtime_revision == RUNTIME_V0_2_0:
        if not isinstance(reference, ExactSubjectReference):
            raise TypeError(f"v0.2.0 {name} must retain exact identity and revision")
        return
    if not isinstance(reference, GovernedReference):
        raise TypeError(f"v0.1.0 {name} must use the legacy governed reference")
    _require_resolved(reference, name)


def _validate_dependencies(
    dependencies: tuple[GovernedReference, ...], runtime_revision: str
) -> None:
    for dependency in dependencies:
        if runtime_revision == RUNTIME_V0_3_0:
            require_exact_resolved_reference(
                dependency,
                (ReferenceRole.LOCKSET, ReferenceRole.DEPENDENCY),
                "dependency",
            )
        elif runtime_revision == RUNTIME_V0_2_0:
            require_resolved_reference(
                dependency,
                (ReferenceRole.LOCKSET, ReferenceRole.DEPENDENCY),
                "dependency",
            )
        else:
            _require_resolved(dependency, "dependency")


def _require_resolved(reference: GovernedReference, name: str) -> None:
    if not isinstance(reference, GovernedReference) or not reference.is_resolved:
        raise ValueError(f"{name} must be exactly resolved")


def _exact_coordinate(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an exact integer")
    return value
