"""Explicit internal result and failure categories."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Generic, Mapping, TypeVar

T = TypeVar("T")


class OutcomeCategory(str, Enum):
    SUCCESS = "success"
    STATIC_INVALIDITY = "static-invalidity"
    INVOCATION_FAILURE = "invocation-failure"
    CONFORMANCE_FAILURE = "conformance-failure"
    IMPLEMENTATION_ERROR = "implementation-error"
    OPERATIONAL_FAILURE = "operational-failure"


@dataclass(frozen=True, slots=True)
class Failure:
    category: OutcomeCategory
    message: str
    details: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if type(self.details) is not tuple:
            raise TypeError("failure details must be an immutable tuple")
        if self.category is OutcomeCategory.SUCCESS:
            raise ValueError("failure cannot use the success category")
        if not self.message:
            raise ValueError("failure message cannot be empty")

    @classmethod
    def from_mapping(
        cls, category: OutcomeCategory, message: str, details: Mapping[str, object]
    ) -> Failure:
        return cls(category, message, tuple(sorted((key, str(value)) for key, value in details.items())))


@dataclass(frozen=True, slots=True)
class Outcome(Generic[T]):
    category: OutcomeCategory
    value: T | None = None
    failure: Failure | None = None

    def __post_init__(self) -> None:
        if self.category is OutcomeCategory.SUCCESS:
            if self.failure is not None:
                raise ValueError("successful outcome cannot contain failure evidence")
        else:
            if self.failure is None or self.failure.category is not self.category:
                raise ValueError("failed outcome must contain matching failure evidence")
            if self.value is not None:
                raise ValueError("failed outcome cannot contain a partial value")

    @property
    def is_success(self) -> bool:
        return self.category is OutcomeCategory.SUCCESS

    @classmethod
    def success(cls, value: T | None = None) -> Outcome[T]:
        return cls(OutcomeCategory.SUCCESS, value=value)

    @classmethod
    def failed(
        cls,
        category: OutcomeCategory,
        message: str,
        *,
        details: Mapping[str, object] | None = None,
    ) -> Outcome[T]:
        if category is OutcomeCategory.SUCCESS:
            raise ValueError("failed outcome requires a failure category")
        failure = Failure.from_mapping(category, message, details or {})
        return cls(category, failure=failure)
