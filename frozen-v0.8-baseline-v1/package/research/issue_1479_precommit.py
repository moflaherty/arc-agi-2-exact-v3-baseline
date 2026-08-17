"""Metadata-only precommit construction for Issue #1479 OPTION_1.

This module deliberately consumes only the approved ConceptARC split manifest.  It
does not open corpus members, derive task semantics, or expose protected content.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


ISSUE = 1479
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5302890309
SELECTION = (
    "AUTHORIZE ISSUE 1479 THREE-STRATEGY INDEPENDENT TRANSFER EVIDENCE AND "
    "SOLVER-READINESS SPRINT \u2014 OPTION_1"
)
GOVERNED_MAIN = "5ae619ec29ebfac7291a9a65fea17748de84abc9"
SPLIT_MANIFEST_SHA256 = (
    "6a39ccc6d92b8bafbc457bacd9c2ad2a2e1aa147730ae84d1f94ce4729e7ef6f"
)
ROLE_LEDGER_SHA256 = (
    "551cea53b756b6ffe408fbd154e9bae8e62765c2eb66ed85840bf2a8f3205a5c"
)
STRATEGIES = (
    "ARC.STRATEGY.COMPONENT_FILL_STATE_INVERSION.V0",
    "ARC.STRATEGY.SEGMENT_TO_ORTHOGONAL_TARGET.V0",
    "ARC.STRATEGY.OCCUPANCY_STOPPED_ANCHOR_RAY.V0",
)
SOURCE_TASK_IDS = frozenset(
    {
        "ExtendToBoundary2",
        "ExtendToBoundary4",
        "ExtendToBoundary6",
        "ExtendToBoundary7",
        "FilledNotFilled5",
        "FilledNotFilled6",
    }
)
ISSUE_1458_SOURCE_TASK_IDS = frozenset(
    {
        "ExtendToBoundary1",
        "ExtendToBoundary5",
        "FilledNotFilled2",
        "FilledNotFilled3",
    }
)
PROTECTED_TASK_IDS = frozenset(
    {
        "ExtendToBoundary8",
        "ExtendToBoundary9",
        "FilledNotFilled8",
        "FilledNotFilled9",
    }
)
QUARANTINE_TASK_IDS = frozenset({"FilledNotFilled1"})
MANDATORY_TASK_IDS = (
    SOURCE_TASK_IDS
    | ISSUE_1458_SOURCE_TASK_IDS
    | PROTECTED_TASK_IDS
    | QUARANTINE_TASK_IDS
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def task_id(member: dict[str, Any]) -> str:
    name = member["name"]
    if not isinstance(name, str) or not name.endswith(".json"):
        raise ValueError("split member name must end in .json")
    return name.removesuffix(".json")


def ordering_digest(strategy: str, identifier: str) -> str:
    return sha256_bytes(f"issue-1479|{strategy}|{identifier}".encode("ascii"))


def exclusion_reasons(member: dict[str, Any]) -> tuple[str, ...]:
    identifier = task_id(member)
    reasons: list[str] = []
    if member["role"] != "DEVELOPMENT_CALIBRATION":
        reasons.append("ROLE_LEDGER_NON_DEVELOPMENT")
    if identifier in SOURCE_TASK_IDS:
        reasons.append("STRATEGY_SOURCE_TASK")
    if identifier in ISSUE_1458_SOURCE_TASK_IDS:
        reasons.append("ISSUE_1458_SOURCE_TASK")
    if identifier in PROTECTED_TASK_IDS:
        reasons.append("EXPLICIT_PROTECTED_TASK")
    if identifier in QUARANTINE_TASK_IDS:
        reasons.append("QUARANTINED_TASK")
    return tuple(reasons)


def build_precommit(manifest: dict[str, Any]) -> dict[str, Any]:
    """Return the governed universe and disjoint allowlists from metadata only."""

    if manifest.get("schema") != "arc-skill-engine.conceptarc-stratified-split.v1":
        raise ValueError("unexpected ConceptARC split schema")
    members = manifest.get("members")
    if not isinstance(members, list) or not members:
        raise ValueError("split manifest members must be a nonempty list")
    identifiers = [task_id(member) for member in members]
    paths = [member["path"] for member in members]
    if len(set(identifiers)) != len(identifiers) or len(set(paths)) != len(paths):
        raise ValueError("task identifiers and paths must be unique")

    universe: list[dict[str, Any]] = []
    eligible: list[dict[str, Any]] = []
    for member in sorted(members, key=lambda row: row["path"]):
        reasons = exclusion_reasons(member)
        row = {
            "blob": member["blob"],
            "bytes": member["bytes"],
            "path": member["path"],
            "raw_sha256": member["raw_sha256"],
            "role": member["role"],
            "task_id": task_id(member),
            "eligible": not reasons,
            "exclusion_reasons": list(reasons),
        }
        universe.append(
            {
                "eligible": row["eligible"],
                "exclusion_reasons": row["exclusion_reasons"],
                "path": row["path"],
                "role": row["role"],
                "task_id": row["task_id"],
            }
        )
        if not reasons:
            eligible.append(row)

    assigned: set[str] = set()
    ordering: dict[str, list[str]] = {}
    allowlists: dict[str, list[dict[str, Any]]] = {}
    for strategy in STRATEGIES:
        ranked = sorted(
            eligible,
            key=lambda row: ordering_digest(strategy, row["task_id"]),
        )
        ordering[strategy] = [row["task_id"] for row in ranked]
        selected: list[dict[str, Any]] = []
        for row in ranked:
            if row["task_id"] in assigned:
                continue
            selected.append(
                {
                    "blob": row["blob"],
                    "bytes": row["bytes"],
                    "ordering_sha256": ordering_digest(strategy, row["task_id"]),
                    "path": row["path"],
                    "raw_sha256": row["raw_sha256"],
                    "role": row["role"],
                    "task_id": row["task_id"],
                }
            )
            assigned.add(row["task_id"])
            if len(selected) == 8:
                break
        if len(selected) != 8:
            raise ValueError("eligible universe cannot supply eight disjoint tasks")
        allowlists[strategy] = selected

    if len(assigned) != 24:
        raise AssertionError("the three strategy allowlists must be disjoint")
    return {
        "schema": "arc-skill-engine.issue-1479-transfer-precommit.v1",
        "issue": ISSUE,
        "ordering_rule": "ascending SHA256(issue-1479|<strategy-id>|<task-id>)",
        "strategy_order": list(STRATEGIES),
        "population_count": len(universe),
        "eligible_count": len(eligible),
        "excluded_count": len(universe) - len(eligible),
        "selected_count": len(assigned),
        "universe": universe,
        "ordering": ordering,
        "allowlists": allowlists,
        "all_selected_distinct": True,
        "corpus_member_opens": 0,
        "training_prefix_opens": 0,
        "test_suffix_bytes_read": 0,
    }


def verify_metadata_file(path: Path, expected_sha256: str) -> bytes:
    value = path.read_bytes()
    if sha256_bytes(value) != expected_sha256:
        raise RuntimeError(f"metadata identity mismatch: {path}")
    return value
