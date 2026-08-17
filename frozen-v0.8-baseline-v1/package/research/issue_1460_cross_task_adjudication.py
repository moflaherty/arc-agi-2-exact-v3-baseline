"""Issue #1460 frozen-program cross-task ambiguity adjudication."""

from __future__ import annotations

import argparse
import binascii
from collections import Counter
from dataclasses import asdict, dataclass
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import time
from typing import Any

from research.issue_1450_high_leverage_vocabulary_tranche import read_training_only
from research.issue_1458_training_exact_program_recovery import (
    RelationalProgram,
    build_scene,
    canonical,
    execute_program,
    mismatch,
    sha256_bytes,
)


ISSUE = 1460
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5296191566
SELECTION = (
    "AUTHORIZE ISSUE 1460 CONCEPTARC QUARANTINED-PROGRAM CROSS-TASK "
    "AMBIGUITY-BREAKING VALIDATION \u2014 OPTION_1"
)
BASELINE = "0694d3de3a17d9d005ba81e79e3a725b2a11eafb"
SCIENTIFIC_HARNESS_COMMIT = "698f8b29b4cfeff205acb8a2106491be5f166554"
SCIENTIFIC_HARNESS_BLOB_SHA1 = "d621ba3fd8a902aba0f1e7fdec678cacb84053c6"
SCIENTIFIC_RUN_INDEX_BLOB_SHA1 = "63d4f6dee6c61acd217d7dab10def5b1b2d41041"
SCIENTIFIC_RUN_INDEX_SHA256 = (
    "329bd215012ec082283797dfec4ccb8774fcd491a8c97736fd525ca01699e1f4"
)
PR_NUMBER = 1459
ENGINE = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development")
TARGET = ENGINE / "research/artifacts/issue-1460-cross-task-adjudication-v1"
ISSUE_1458 = ENGINE / "research/artifacts/issue-1458-conceptarc-program-recovery-v1"
SPLIT_ROOT = ENGINE / "research/artifacts/issue-1429-conceptarc-precommit-v1"
SOURCE_ROOT = ENGINE / "research/artifacts/issue-1431-conceptarc-development-v1"
PRIOR_CUSTODY_ROOT = (
    ENGINE / "research/artifacts/issue-1450-conceptarc-high-leverage-vocabulary-v1"
)
FROZEN_RUNTIME = ENGINE / "research/issue_1458_training_exact_program_recovery.py"

EXTEND_TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary2.json",
    "corpus/ExtendToBoundary/ExtendToBoundary3.json",
    "corpus/ExtendToBoundary/ExtendToBoundary4.json",
    "corpus/ExtendToBoundary/ExtendToBoundary6.json",
    "corpus/ExtendToBoundary/ExtendToBoundary7.json",
    "corpus/ExtendToBoundary/ExtendToBoundary10.json",
)
FILLED_TASKS = (
    "corpus/FilledNotFilled/FilledNotFilled1.json",
    "corpus/FilledNotFilled/FilledNotFilled4.json",
    "corpus/FilledNotFilled/FilledNotFilled5.json",
    "corpus/FilledNotFilled/FilledNotFilled6.json",
    "corpus/FilledNotFilled/FilledNotFilled7.json",
    "corpus/FilledNotFilled/FilledNotFilled10.json",
)
TASKS = EXTEND_TASKS + FILLED_TASKS
SOURCE_TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary1.json",
    "corpus/FilledNotFilled/FilledNotFilled2.json",
    "corpus/FilledNotFilled/FilledNotFilled3.json",
)
PROTECTED_COLLISION_SENTINELS = (
    "corpus/ExtendToBoundary/ExtendToBoundary8.json",
    "corpus/ExtendToBoundary/ExtendToBoundary9.json",
    "corpus/FilledNotFilled/FilledNotFilled8.json",
    "corpus/FilledNotFilled/FilledNotFilled9.json",
)
SUPPORT_BY_SOURCE = {
    SOURCE_TASKS[0]: EXTEND_TASKS,
    SOURCE_TASKS[1]: FILLED_TASKS,
    SOURCE_TASKS[2]: FILLED_TASKS,
}
EXPECTED_PROGRAM_COUNTS = {SOURCE_TASKS[0]: 6, SOURCE_TASKS[1]: 6, SOURCE_TASKS[2]: 8}
EXPECTED_1458 = {
    "evidence-index.json": "d11e8095809587cc3488539d1228dc4223dd9176f1427ed1a4a008eee6496215",
    "publication-evidence-index.json": "42f55322a34dc761044cb408d420247f1d18ce868ba32c2d401069972b72621a",
    "grammar-record.json": "d0232b268a05c958b64f27e659e075227b9ea53725eb71397d263a60eb480c4d",
    "exactness-record.json": "61a4ac075c2028ddd1dce6cd8799b4c3ec91545b8da779c02fee0dc729dd0a78",
    "leave-one-out-record.json": "9e74432b9a9d6126e9b7f4c22e9245707aeee46caab1d6053b7b7c931d51b84f",
    "ambiguity-record.json": "9478c673c316b00a6a175f3b27c390f8ba3f49a7188f751aad2c17bb6f2712eb",
    "program-proposals.json": "1c007c9661c366ba311675ff9ec009f4f5cf64c0b69ae28848c04acc756f35b1",
    "terminal-summary.json": "ed5044c816c9af99bb8a9c3fb7b9fb9e54073c46bda8d28531601f07760a2b04",
}
EXPECTED_PREDECESSORS = {
    SPLIT_ROOT / "evidence-index.json": "8534a3c18319d95eb09ee70b75609b894e5f20944f1196c98cfad72cf8f14d86",
    SPLIT_ROOT / "split-manifest.json": "6a39ccc6d92b8bafbc457bacd9c2ad2a2e1aa147730ae84d1f94ce4729e7ef6f",
    SOURCE_ROOT / "evidence-index.json": "3e32d65c9faecf0d574da38723e9915e1745c594740312a514362b53af9d03e1",
    PRIOR_CUSTODY_ROOT / "evidence-index.json": "8a440a30c16029d0354309b474df20216179e4d932fb4160f573ee60ade57c8e",
    PRIOR_CUSTODY_ROOT / "publication-evidence-index.json": "826db8bf435526b7fd6c887aef75622bdc0d8e781afe93039d5ca738019e28e2",
    PRIOR_CUSTODY_ROOT / "training-custody.json": "466b22dcf948b3d22d36638795dd5bafee9678097f07a713f15de78a350874bf",
    FROZEN_RUNTIME: "48b7b95a96276e90a3111f38d80cd898d9dbea5aececd0dcd97b4e180eeb8de6",
}
REQUIRED_LABELS = {"DECISION_REQUIRED", "blocked", "codex-ready", "decision", "research"}
PROGRAM_TASK_CEILING = 120
TASK_SECONDS = 30.0
EXPECTED_PREPUBLICATION = {
    "adjudication-record.json",
    "authority-authentication.json",
    "evidence-index.json",
    "frozen-candidate-record.json",
    "mismatch-record.json",
    "negative-results.json",
    "observable-signature-record.json",
    "replay-record.json",
    "split-role-authentication.json",
    "support-ranking.json",
    "terminal-summary.json",
    "training-custody.json",
    "training-prefix-boundary-marker.json",
    "zero-effects.json",
}


Grid = list[list[int]]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def write_json(name: str, value: object) -> None:
    (TARGET / name).write_bytes(canonical(value))


def git_text(*arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments), cwd=ENGINE, check=True, capture_output=True, text=True
    ).stdout.strip()


def gh_json(endpoint: str) -> dict[str, Any]:
    result = subprocess.run(
        ("gh", "api", endpoint), check=True, capture_output=True
    )
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise RuntimeError(f"GITHUB_OBJECT_REQUIRED:{endpoint}")
    return value


def verify_index(root: Path, name: str) -> None:
    index = load_json(root / name)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError(f"INDEX_SCHEMA:{root}:{name}")
    for row in index.get("rows", []):
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{root}:{name}:{row['path']}")


def verify_source_index() -> None:
    """Verify committed source evidence without opening inventoried task bytes."""

    index = load_json(SOURCE_ROOT / "evidence-index.json")
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError("SOURCE_INDEX_SCHEMA")
    rows = {row["path"]: row for row in index.get("rows", [])}
    if sum(path.startswith("development/") for path in rows) != 128:
        raise RuntimeError("SOURCE_INDEX_DEVELOPMENT_POPULATION")
    for name in ("blob-open-ledger.json", "materialization-record.json"):
        row = rows[name]
        path = SOURCE_ROOT / name
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"SOURCE_INDEX_MEMBER:{name}")


def source_path(corpus_path: str) -> Path:
    relative = PurePosixPath(corpus_path)
    if relative.is_absolute() or relative.parts[0] != "corpus" or ".." in relative.parts:
        raise RuntimeError(f"SOURCE_PATH:{corpus_path}")
    destination = SOURCE.joinpath(*relative.parts[1:]).resolve()
    if SOURCE.resolve() not in destination.parents:
        raise RuntimeError(f"SOURCE_ESCAPE:{corpus_path}")
    return destination


def authenticate_governed_main(main_sha: str, *, require_exact_main: bool) -> str:
    if require_exact_main:
        if main_sha != BASELINE:
            raise RuntimeError("GOVERNED_MAIN_ADVANCED_BEFORE_RUN")
        return "EXACT"
    comparison = gh_json(
        f"repos/moflaherty/arc-skill-engine/compare/{BASELINE}...{main_sha}"
    )
    if (
        comparison.get("status") not in {"ahead", "identical"}
        or comparison.get("base_commit", {}).get("sha") != BASELINE
    ):
        raise RuntimeError("GOVERNED_BASELINE_NOT_MAIN_ANCESTOR")
    return "ANCESTOR_OR_EXACT"


def validate_issue_envelope(
    issue: dict[str, Any], labels: set[str], *, require_active_authority: bool
) -> None:
    if (
        issue["user"]["login"] != OWNER
        or issue["author_association"] != "OWNER"
        or issue["state"] not in {"open", "closed"}
        or issue["comments"] < 1
    ):
        raise RuntimeError("ISSUE_AUTHORITY")
    if require_active_authority and (
        issue["state"] != "open"
        or issue["comments"] != 1
        or not REQUIRED_LABELS <= labels
    ):
        raise RuntimeError("ACTIVE_ISSUE_AUTHORITY")


def authenticate_scientific_harness_revision() -> dict[str, str]:
    path = "research/issue_1460_cross_task_adjudication.py"
    commit = gh_json(
        f"repos/moflaherty/arc-skill-engine/commits/{SCIENTIFIC_HARNESS_COMMIT}"
    )
    content = gh_json(
        f"repos/moflaherty/arc-skill-engine/contents/{path}"
        f"?ref={SCIENTIFIC_HARNESS_COMMIT}"
    )
    parents = commit.get("parents", [])
    if (
        len(parents) != 1
        or parents[0].get("sha") != BASELINE
        or content.get("path") != path
        or content.get("sha") != SCIENTIFIC_HARNESS_BLOB_SHA1
    ):
        raise RuntimeError("SCIENTIFIC_HARNESS_PROVENANCE")
    return {
        "scientific_harness_blob_sha1": SCIENTIFIC_HARNESS_BLOB_SHA1,
        "scientific_harness_commit": SCIENTIFIC_HARNESS_COMMIT,
        "scientific_harness_path": path,
    }


def authenticate_scientific_run_manifest(
    *, allow_preseal_authority: bool = False
) -> dict[str, str]:
    """Authenticate scientific artifacts against the commit made after the sole run."""

    relative = (
        "research/artifacts/issue-1460-cross-task-adjudication-v1/"
        "evidence-index.json"
    )
    content = gh_json(
        f"repos/moflaherty/arc-skill-engine/contents/{relative}"
        f"?ref={SCIENTIFIC_HARNESS_COMMIT}"
    )
    if (
        content.get("path") != relative
        or content.get("sha") != SCIENTIFIC_RUN_INDEX_BLOB_SHA1
        or content.get("encoding") != "base64"
    ):
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_PROVENANCE")
    try:
        encoded = "".join(content["content"].split())
        index_bytes = base64.b64decode(encoded, validate=True)
        index = json.loads(index_bytes)
    except (binascii.Error, KeyError, ValueError, TypeError) as error:
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_CONTENT") from error
    if (
        hashlib.sha256(index_bytes).hexdigest() != SCIENTIFIC_RUN_INDEX_SHA256
        or index.get("self_excluding") is not True
        or index.get("verification_errors") != 0
    ):
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_IDENTITY")
    rows = {row["path"]: row for row in index.get("rows", [])}
    expected = EXPECTED_PREPUBLICATION - {"evidence-index.json"}
    if set(rows) != expected:
        raise RuntimeError("SCIENTIFIC_RUN_INDEX_POPULATION")
    for name, row in rows.items():
        path = TARGET / name
        if name == "authority-authentication.json":
            authority = load_json(path)
            provenance = {
                key: authority.pop(key, None)
                for key in (
                    "scientific_harness_blob_sha1",
                    "scientific_harness_commit",
                    "scientific_harness_path",
                )
            }
            expected_provenance = {
                "scientific_harness_blob_sha1": SCIENTIFIC_HARNESS_BLOB_SHA1,
                "scientific_harness_commit": SCIENTIFIC_HARNESS_COMMIT,
                "scientific_harness_path": (
                    "research/issue_1460_cross_task_adjudication.py"
                ),
            }
            preseal_authority = all(value is None for value in provenance.values())
            if provenance != expected_provenance and not (
                allow_preseal_authority and preseal_authority
            ):
                raise RuntimeError("SCIENTIFIC_RUN_AUTHORITY_PROVENANCE")
            artifact = canonical(authority)
        else:
            artifact = path.read_bytes()
        if len(artifact) != row["bytes"] or sha256_bytes(artifact) != row["sha256"]:
            raise RuntimeError(f"SCIENTIFIC_RUN_ARTIFACT:{name}")
    return {
        "scientific_run_commit": SCIENTIFIC_HARNESS_COMMIT,
        "scientific_run_index_blob_sha1": SCIENTIFIC_RUN_INDEX_BLOB_SHA1,
        "scientific_run_index_sha256": SCIENTIFIC_RUN_INDEX_SHA256,
    }


def authenticate_local_frozen_checkout(head: str, *, required: bool) -> str:
    if not required:
        return "NOT_REQUIRED_POST_RUN"
    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", BASELINE, head),
        cwd=ENGINE,
        check=False,
    ).returncode:
        raise RuntimeError("BASELINE_NOT_ANCESTOR")
    if subprocess.run(
        (
            "git",
            "diff",
            "--quiet",
            BASELINE,
            "--",
            "research/issue_1458_training_exact_program_recovery.py",
            "research/artifacts/issue-1458-conceptarc-program-recovery-v1",
        ),
        cwd=ENGINE,
        check=False,
    ).returncode:
        raise RuntimeError("FROZEN_1458_WORKTREE_DRIFT")
    return "VERIFIED_FOR_ONE_TIME_RUN"


def authenticate_authority(
    *, require_exact_main: bool, require_active_authority: bool
) -> dict[str, Any]:
    issue = gh_json(f"repos/moflaherty/arc-skill-engine/issues/{ISSUE}")
    comment = gh_json(
        f"repos/moflaherty/arc-skill-engine/issues/comments/{SELECTION_COMMENT_ID}"
    )
    pull = gh_json(f"repos/moflaherty/arc-skill-engine/pulls/{PR_NUMBER}")
    main = gh_json("repos/moflaherty/arc-skill-engine/git/ref/heads/main")
    checks = gh_json(
        f"repos/moflaherty/arc-skill-engine/commits/{BASELINE}/check-runs"
    )
    labels = {row["name"] for row in issue["labels"]}
    validate_issue_envelope(
        issue, labels, require_active_authority=require_active_authority
    )
    if (
        comment["id"] != SELECTION_COMMENT_ID
        or not comment["issue_url"].endswith(f"/issues/{ISSUE}")
        or comment["body"] != SELECTION
        or comment["user"]["login"] != OWNER
        or comment["author_association"] != "OWNER"
        or comment["created_at"] != comment["updated_at"]
    ):
        raise RuntimeError("OWNER_SELECTION")
    validate = [row for row in checks["check_runs"] if row["name"] == "validate"]
    if (
        pull.get("merged") is not True
        or pull.get("merge_commit_sha") != BASELINE
        or pull.get("merged_by", {}).get("login") != OWNER
        or len(validate) != 1
        or validate[0]["status"] != "completed"
        or validate[0]["conclusion"] != "success"
    ):
        raise RuntimeError("MERGED_BASELINE")
    main_sha = main["object"]["sha"]
    baseline_relation = authenticate_governed_main(
        main_sha, require_exact_main=require_exact_main
    )
    head = git_text("rev-parse", "HEAD")
    local_checkout_relation = authenticate_local_frozen_checkout(
        head, required=require_exact_main
    )
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "engine_commit": head,
        "issue_comment_count": issue["comments"],
        "labels": sorted(labels),
        "local_checkout_relation": local_checkout_relation,
        "merged_pr": PR_NUMBER,
        "owner": OWNER,
        "repository_health_validate_check_id": validate[0]["id"],
        "repository_health_validate_conclusion": validate[0]["conclusion"].upper(),
        "governed_baseline_relation": baseline_relation,
        "governed_main_at_authentication": main_sha,
        "selection": SELECTION,
        "selection_comment_id": SELECTION_COMMENT_ID,
    }


def authenticate_split_and_source(
    *, require_source_checkout: bool
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    for path, expected in EXPECTED_PREDECESSORS.items():
        if digest(path) != expected:
            raise RuntimeError(f"PREDECESSOR_IDENTITY:{path}")
    verify_index(SPLIT_ROOT, "evidence-index.json")
    verify_source_index()
    verify_index(PRIOR_CUSTODY_ROOT, "evidence-index.json")
    verify_index(PRIOR_CUSTODY_ROOT, "publication-evidence-index.json")
    split = load_json(SPLIT_ROOT / "split-manifest.json")
    members = {row["path"]: row for row in split["members"]}
    if len(members) != 160 or split["counts"] != {
        "DEVELOPMENT_CALIBRATION": 128,
        "EXCLUDED_CONTENT_COLLISION": 0,
        "PROTECTED_VALIDATION": 32,
    }:
        raise RuntimeError("SPLIT_POPULATION")
    if any(members.get(path, {}).get("role") != "DEVELOPMENT_CALIBRATION" for path in TASKS):
        raise RuntimeError("ALLOWLIST_ROLE")
    if any(members.get(path, {}).get("role") != "PROTECTED_VALIDATION" for path in PROTECTED_COLLISION_SENTINELS):
        raise RuntimeError("PROTECTED_ROLE_COLLISION")
    if set(TASKS) & (set(SOURCE_TASKS) | set(PROTECTED_COLLISION_SENTINELS)):
        raise RuntimeError("ALLOWLIST_COLLISION")
    prior = load_json(PRIOR_CUSTODY_ROOT / "training-custody.json")
    prior_rows = {row["path"]: row for row in prior["rows"]}
    if (
        prior.get("training_prefix_opens") != 128
        or prior.get("development_test_input_bytes_read") != 0
        or prior.get("development_test_output_bytes_read") != 0
        or prior.get("protected_blob_opens") != 0
        or prior.get("protected_solver_runs") != 0
    ):
        raise RuntimeError("PRIOR_CUSTODY")
    authenticated: dict[str, dict[str, Any]] = {}
    for path in TASKS:
        member = members[path]
        custody = prior_rows.get(path)
        if custody is None:
            raise RuntimeError(f"SOURCE_METADATA:{path}")
        if member["bytes"] != (
            custody["training_prefix_bytes_read"] + custody["test_suffix_bytes_unread"]
        ):
            raise RuntimeError(f"SOURCE_SIZE:{path}")
        if require_source_checkout:
            source = source_path(path)
            if not source.is_file() or source.stat().st_size != member["bytes"]:
                raise RuntimeError(f"SOURCE_CHECKOUT:{path}")
        authenticated[path] = {
            "blob": member["blob"],
            "canonical_sha256": member["canonical_sha256"],
            "path": path,
            "raw_bytes": member["bytes"],
            "raw_sha256": member["raw_sha256"],
            "role": member["role"],
            "test_suffix_bytes_unread": custody["test_suffix_bytes_unread"],
            "training_pair_count": custody["training_pair_count"],
            "training_prefix_bytes_read": custody["training_prefix_bytes_read"],
            "training_prefix_sha256": custody["training_prefix_sha256"],
        }
    record = {
        "allowlist_count": len(TASKS),
        "allowlist_paths": list(TASKS),
        "development_calibration_count": 12,
        "prior_custody_evidence_sha256": EXPECTED_PREDECESSORS[
            PRIOR_CUSTODY_ROOT / "training-custody.json"
        ],
        "protected_collision_sentinels": list(PROTECTED_COLLISION_SENTINELS),
        "protected_role_collision_count": 0,
        "source_evidence_index_sha256": EXPECTED_PREDECESSORS[
            SOURCE_ROOT / "evidence-index.json"
        ],
        "split_manifest_sha256": EXPECTED_PREDECESSORS[SPLIT_ROOT / "split-manifest.json"],
        "task_rows": [authenticated[path] for path in TASKS],
    }
    return record, authenticated


@dataclass(frozen=True, slots=True)
class FrozenCandidate:
    source_task: str
    order: int
    program: RelationalProgram
    description_length: int
    program_bytes: bytes

    @property
    def identity(self) -> str:
        return self.program.identity


def load_frozen_candidates() -> tuple[FrozenCandidate, ...]:
    for name, expected in EXPECTED_1458.items():
        if digest(ISSUE_1458 / name) != expected:
            raise RuntimeError(f"ISSUE_1458_IDENTITY:{name}")
    verify_index(ISSUE_1458, "evidence-index.json")
    verify_index(ISSUE_1458, "publication-evidence-index.json")
    exactness_path = ISSUE_1458 / "exactness-record.json"
    exactness_bytes = exactness_path.read_bytes()
    exactness = json.loads(exactness_bytes)
    if canonical(exactness) != exactness_bytes:
        raise RuntimeError("EXACTNESS_NOT_CANONICAL")
    rows = {row["path"]: row for row in exactness["task_rows"]}
    if set(rows) != {
        "corpus/ExtendToBoundary/ExtendToBoundary5.json",
        *SOURCE_TASKS,
    }:
        raise RuntimeError("ISSUE_1458_EXACTNESS_SCOPE")
    candidates: list[FrozenCandidate] = []
    for source_task in SOURCE_TASKS:
        source_rows = rows[source_task]["exact_programs"]
        if (
            rows[source_task]["disposition"]
            != "TRAINING_EXACT_AMBIGUOUS_PROGRAMS_QUARANTINED"
            or len(source_rows) != EXPECTED_PROGRAM_COUNTS[source_task]
        ):
            raise RuntimeError(f"FROZEN_PROGRAM_COUNT:{source_task}")
        for order, row in enumerate(source_rows):
            fields = {
                name: row[name]
                for name in (
                    "family",
                    "selector",
                    "transform",
                    "connectivity",
                    "direction_policy",
                    "include_source",
                    "include_boundary",
                    "depth",
                )
            }
            program = RelationalProgram(**fields)
            program_bytes = canonical(asdict(program))
            if (
                program.identity != row["program_identity"]
                or len(program_bytes) != row["description_length"]
                or program.description_length != row["description_length"]
            ):
                raise RuntimeError(f"FROZEN_PROGRAM_BYTES:{row['program_identity']}")
            candidates.append(
                FrozenCandidate(
                    source_task,
                    order,
                    program,
                    row["description_length"],
                    program_bytes,
                )
            )
    if len(candidates) != 20 or len({row.identity for row in candidates}) != 20:
        raise RuntimeError("FROZEN_PROGRAM_CARDINALITY")
    return tuple(candidates)


def frozen_candidate_record(candidates: tuple[FrozenCandidate, ...]) -> dict[str, Any]:
    return {
        "candidate_order_changed": False,
        "frozen_candidate_count": len(candidates),
        "frozen_exactness_sha256": EXPECTED_1458["exactness-record.json"],
        "frozen_grammar_sha256": EXPECTED_1458["grammar-record.json"],
        "grammar_edits": 0,
        "rows": [
            {
                "description_length": row.description_length,
                "frozen_order": row.order,
                "program": asdict(row.program),
                "program_bytes_base64": base64.b64encode(row.program_bytes).decode("ascii"),
                "program_bytes_sha256": row.identity,
                "program_identity": row.identity,
                "source_task": row.source_task,
            }
            for row in candidates
        ],
        "synthesized_candidates": 0,
    }


def _grid_identity(grid: Grid) -> str:
    return sha256_bytes(canonical(grid))


def evaluate_candidate_on_task(
    candidate: FrozenCandidate,
    support_task: str,
    pairs: list[dict[str, Any]],
    scenes: list[Any],
    deadline: float,
) -> dict[str, Any]:
    observations = []
    first_mismatch = None
    execution_error = None
    for pair_index, pair in enumerate(pairs):
        if time.monotonic() > deadline:
            raise TimeoutError(f"TASK_WALL_TIME:{support_task}")
        expected_identity = _grid_identity(pair["output"])
        try:
            prediction = execute_program(
                candidate.program,
                scenes[pair_index],
                (ISSUE, candidate.identity, support_task, pair_index),
            )
            prediction_identity = _grid_identity(prediction)
            diagnostic = mismatch(prediction, pair["output"])
        except (AssertionError, IndexError, KeyError, TypeError, ValueError) as error:
            prediction_identity = None
            diagnostic = None
            execution_error = {
                "message": str(error),
                "pair": pair_index,
                "type": type(error).__name__,
            }
        observation = {
            "expected_output_identity": expected_identity,
            "pair": pair_index,
            "prediction_identity": prediction_identity,
        }
        observations.append(observation)
        if execution_error is not None:
            break
        if diagnostic is not None:
            first_mismatch = {
                "diagnostic": diagnostic,
                **observation,
            }
            break
    return {
        "description_length": candidate.description_length,
        "exact_task_support": first_mismatch is None and execution_error is None,
        "execution_error": execution_error,
        "first_mismatch": first_mismatch,
        "pair_observations": observations,
        "pairs_evaluated": len(observations),
        "program_bytes_sha256": candidate.identity,
        "program_identity": candidate.identity,
        "source_task": candidate.source_task,
        "support_task": support_task,
    }


def _signature_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "exact_task_support": row["exact_task_support"],
        "execution_error": row["execution_error"],
        "first_mismatch": row["first_mismatch"],
        "pair_observations": row["pair_observations"],
    }


def build_observable_signatures(
    candidates: tuple[FrozenCandidate, ...], replay_rows: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    replay = {(row["program_identity"], row["support_task"]): row for row in replay_rows}
    signatures = []
    class_rows = []
    for source_task in SOURCE_TASKS:
        source_candidates = [row for row in candidates if row.source_task == source_task]
        classes: dict[str, dict[str, Any]] = {}
        for candidate in source_candidates:
            task_signature = []
            for task in TASKS:
                if task in SUPPORT_BY_SOURCE[source_task]:
                    task_signature.append(
                        {"path": task, **_signature_payload(replay[candidate.identity, task])}
                    )
                else:
                    task_signature.append(
                        {"path": task, "scope": "NOT_EVALUATED_FAMILY_BOUNDARY"}
                    )
            signature_bytes = canonical(task_signature)
            signature_identity = sha256_bytes(signature_bytes)
            signatures.append(
                {
                    "complete_task_count": len(task_signature),
                    "observable_signature": task_signature,
                    "observable_signature_bytes_sha256": signature_identity,
                    "program_identity": candidate.identity,
                    "source_task": source_task,
                }
            )
            entry = classes.setdefault(
                signature_identity,
                {
                    "member_programs": [],
                    "observable_signature_bytes_sha256": signature_identity,
                    "source_task": source_task,
                    "support_tasks": [
                        task
                        for task in SUPPORT_BY_SOURCE[source_task]
                        if replay[candidate.identity, task]["exact_task_support"]
                    ],
                },
            )
            entry["member_programs"].append(
                {
                    "description_length": candidate.description_length,
                    "program_identity": candidate.identity,
                }
            )
        for row in classes.values():
            row["member_count"] = len(row["member_programs"])
            row["support_count"] = len(row["support_tasks"])
            class_rows.append(row)
    return signatures, class_rows


def classify_support(classes: list[dict[str, Any]]) -> tuple[str, str | None]:
    if not classes:
        raise RuntimeError("SIGNATURE_CLASSES_REQUIRED")
    maximum = max(row["support_count"] for row in classes)
    leaders = [row for row in classes if row["support_count"] == maximum]
    if maximum == 0:
        return "NEGATIVE_TRANSFER_QUARANTINED", None
    if len(leaders) == 1 and maximum >= 2:
        return "CROSS_TASK_UNIQUE_LEADER_PROPOSED", leaders[0][
            "observable_signature_bytes_sha256"
        ]
    return "AMBIGUITY_PERSISTS_QUARANTINED", None


def rank_and_adjudicate(
    candidates: tuple[FrozenCandidate, ...], class_rows: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rankings = []
    adjudications = []
    for source_task in SOURCE_TASKS:
        classes = [row for row in class_rows if row["source_task"] == source_task]
        ranked = sorted(
            classes,
            key=lambda row: (-row["support_count"], row["observable_signature_bytes_sha256"]),
        )
        for rank, row in enumerate(ranked, 1):
            row["rank"] = rank
        disposition, leader = classify_support(ranked)
        rankings.append({"ranked_signature_classes": ranked, "source_task": source_task})
        winner = next(
            (
                row
                for row in ranked
                if row["observable_signature_bytes_sha256"] == leader
            ),
            None,
        )
        adjudications.append(
            {
                "admission_authorized": False,
                "corpus_insertion_authorized": False,
                "default_solver_integration_authorized": False,
                "disposition": disposition,
                "lifecycle": "PROPOSED" if winner is not None else "QUARANTINED",
                "program_set_size": sum(
                    candidate.source_task == source_task for candidate in candidates
                ),
                "runtime_emission_authorized": False,
                "source_task": source_task,
                "test_prediction_authorized": False,
                "winning_signature_class": winner,
            }
        )
    return rankings, adjudications


def _evidence_index(excluded: set[str]) -> dict[str, Any]:
    return {
        "rows": [
            {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
            for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.name not in excluded
        ],
        "self_excluding": True,
        "verification_errors": 0,
    }


def preflight(
    *,
    require_active_authority: bool,
    require_exact_main: bool,
    require_source_checkout: bool,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, dict[str, Any]],
    tuple[FrozenCandidate, ...],
]:
    authority = authenticate_authority(
        require_exact_main=require_exact_main,
        require_active_authority=require_active_authority,
    )
    split_record, source_metadata = authenticate_split_and_source(
        require_source_checkout=require_source_checkout
    )
    candidates = load_frozen_candidates()
    return authority, split_record, source_metadata, candidates


def run() -> None:
    authority, split_record, source_metadata, candidates = preflight(
        require_active_authority=True,
        require_exact_main=True,
        require_source_checkout=True,
    )
    if TARGET.exists():
        raise RuntimeError("EVIDENCE_ROOT_ALREADY_EXISTS")
    TARGET.mkdir(parents=False)
    write_json("authority-authentication.json", authority)
    write_json("split-role-authentication.json", split_record)
    write_json("frozen-candidate-record.json", frozen_candidate_record(candidates))
    write_json(
        "training-prefix-boundary-marker.json",
        {
            **authority,
            "frozen_source_programs": len(candidates),
            "independent_tasks": len(TASKS),
            "per_task_seconds": TASK_SECONDS,
            "program_task_evaluation_ceiling": PROGRAM_TASK_CEILING,
            "protected_access_authorized": False,
            "scientific_retries_authorized": 0,
            "scientific_runs_authorized": 1,
            "source_task_reopens_authorized": 0,
            "test_input_access_authorized": False,
            "test_output_access_authorized": False,
            "training_prefix_open_ceiling": len(TASKS),
        },
    )
    pairs_by_path: dict[str, list[dict[str, Any]]] = {}
    custody_rows = []
    for path in TASKS:
        expected = source_metadata[path]
        pairs, bytes_read, prefix_sha256 = read_training_only(source_path(path))
        if (
            bytes_read != expected["training_prefix_bytes_read"]
            or prefix_sha256 != expected["training_prefix_sha256"]
            or len(pairs) != expected["training_pair_count"]
        ):
            raise RuntimeError(f"TRAINING_CUSTODY:{path}")
        pairs_by_path[path] = pairs
        custody_rows.append(
            {
                "path": path,
                "role": "DEVELOPMENT_CALIBRATION",
                "source_blob": expected["blob"],
                "test_suffix_bytes_unread": expected["test_suffix_bytes_unread"],
                "training_pair_count": len(pairs),
                "training_prefix_bytes_read": bytes_read,
                "training_prefix_sha256": prefix_sha256,
            }
        )
    write_json(
        "training-custody.json",
        {
            "development_test_input_bytes_read": 0,
            "development_test_output_bytes_read": 0,
            "protected_bytes_read": 0,
            "rows": custody_rows,
            "source_task_reopens": 0,
            "training_prefix_opens": len(custody_rows),
        },
    )
    replay_rows = []
    task_elapsed = []
    pair_executions = 0
    for support_task in TASKS:
        started = time.monotonic()
        deadline = started + TASK_SECONDS
        pairs = pairs_by_path[support_task]
        scenes = [
            build_scene(pair["input"], (ISSUE, support_task, "scene", index))
            for index, pair in enumerate(pairs)
        ]
        relevant = [
            row for row in candidates if support_task in SUPPORT_BY_SOURCE[row.source_task]
        ]
        for candidate in relevant:
            result = evaluate_candidate_on_task(
                candidate, support_task, pairs, scenes, deadline
            )
            pair_executions += result["pairs_evaluated"]
            replay_rows.append(result)
        elapsed = time.monotonic() - started
        if elapsed > TASK_SECONDS:
            raise TimeoutError(f"TASK_WALL_TIME:{support_task}")
        task_elapsed.append({"elapsed_seconds": round(elapsed, 6), "path": support_task})
    if len(replay_rows) != PROGRAM_TASK_CEILING:
        raise RuntimeError("PROGRAM_TASK_EVALUATION_COUNT")
    signatures, signature_classes = build_observable_signatures(candidates, replay_rows)
    rankings, adjudications = rank_and_adjudicate(candidates, signature_classes)
    write_json(
        "replay-record.json",
        {
            "candidate_pair_executions": pair_executions,
            "program_task_evaluations": len(replay_rows),
            "rows": replay_rows,
            "task_elapsed": task_elapsed,
        },
    )
    write_json(
        "mismatch-record.json",
        {
            "exact_support_rows": sum(row["exact_task_support"] for row in replay_rows),
            "rows": [
                {
                    "description_length": row["description_length"],
                    "execution_error": row["execution_error"],
                    "first_mismatch": row["first_mismatch"],
                    "program_identity": row["program_identity"],
                    "source_task": row["source_task"],
                    "support_task": row["support_task"],
                }
                for row in replay_rows
                if not row["exact_task_support"]
            ],
        },
    )
    write_json(
        "observable-signature-record.json",
        {"class_rows": signature_classes, "program_rows": signatures},
    )
    write_json("support-ranking.json", {"rows": rankings})
    write_json("adjudication-record.json", {"rows": adjudications})
    write_json(
        "negative-results.json",
        {
            "rows": [
                row
                for row in adjudications
                if row["disposition"] != "CROSS_TASK_UNIQUE_LEADER_PROPOSED"
            ]
        },
    )
    write_json(
        "zero-effects.json",
        {
            "admitted_vocabulary_changes": 0,
            "candidate_order_changes": 0,
            "candidate_synthesis_runs": 0,
            "corpus_insertions": 0,
            "default_solver_integrations": 0,
            "experiment_split_changes": 0,
            "fixed_coordinate_dispatches": 0,
            "frozen_grammar_changes": 0,
            "frozen_program_changes": 0,
            "hosted_model_calls": 0,
            "paper_claim_changes": 0,
            "protected_accesses": 0,
            "public_api_changes": 0,
            "runtime_emissions": 0,
            "source_task_reopens": 0,
            "task_id_program_dispatches": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
        },
    )
    counts = Counter(row["disposition"] for row in adjudications)
    write_json(
        "terminal-summary.json",
        {
            "classified_program_sets": len(adjudications),
            "completion_state": "COMPLETE_WITH_FINDINGS",
            "disposition_counts": dict(sorted(counts.items())),
            "duplicate_program_sets": 0,
            "frozen_source_programs": len(candidates),
            "independent_tasks": len(TASKS),
            "missing_program_sets": 0,
            "program_task_evaluations": len(replay_rows),
            "protected_accesses": 0,
            "scientific_retries": 0,
            "scientific_runs": 1,
            "silent_program_sets": 0,
            "source_task_reopens": 0,
            "status": "COMPLETE_WITH_FINDINGS",
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "training_prefix_opens": len(custody_rows),
            "unresolved_program_sets": 0,
        },
    )
    write_json("evidence-index.json", _evidence_index({"evidence-index.json"}))
    print(
        canonical(
            {
                "dispositions": dict(sorted(counts.items())),
                "evidence_index": digest(TARGET / "evidence-index.json"),
                "result": "ISSUE_1460_SCIENTIFIC_RUN_COMPLETE",
            }
        ).decode().strip()
    )


def preserve(*, allow_preseal_authority: bool = False) -> dict[str, Any]:
    preflight(
        require_active_authority=False,
        require_exact_main=False,
        require_source_checkout=False,
    )
    if not TARGET.is_dir():
        raise RuntimeError("EVIDENCE_ROOT_MISSING")
    scientific_run = authenticate_scientific_run_manifest(
        allow_preseal_authority=allow_preseal_authority
    )
    verify_index(TARGET, "evidence-index.json")
    terminal = load_json(TARGET / "terminal-summary.json")
    zero = load_json(TARGET / "zero-effects.json")
    if (
        terminal.get("scientific_runs") != 1
        or terminal.get("scientific_retries") != 0
        or terminal.get("training_prefix_opens") != 12
        or terminal.get("program_task_evaluations") != 120
        or terminal.get("classified_program_sets") != 3
        or terminal.get("unresolved_program_sets") != 0
        or any(value != 0 for value in zero.values())
    ):
        raise RuntimeError("PRESERVATION_INVARIANT")
    return {
        "frozen_grammar_sha256": EXPECTED_1458["grammar-record.json"],
        "frozen_program_count": 20,
        "protected_accesses": 0,
        "result": "PASS",
        **scientific_run,
        "scientific_retries": 0,
        "source_task_reopens": 0,
        "test_input_accesses": 0,
        "test_output_accesses": 0,
    }


def seal_scientific_provenance() -> None:
    if not TARGET.is_dir():
        raise RuntimeError("EVIDENCE_ROOT_MISSING")
    verify_index(TARGET, "evidence-index.json")
    authority = load_json(TARGET / "authority-authentication.json")
    authority.update(authenticate_scientific_harness_revision())
    write_json("authority-authentication.json", authority)
    write_json(
        "evidence-index.json",
        _evidence_index(
            {
                "evidence-index.json",
                "publication-evidence-index.json",
                "validation-record.json",
            }
        ),
    )
    verify_index(TARGET, "evidence-index.json")


def prepare_publication() -> tuple[dict[str, Any], dict[str, Any]]:
    before_seal = preserve(allow_preseal_authority=True)
    seal_scientific_provenance()
    after_seal = preserve()
    return before_seal, after_seal


def publish() -> None:
    preseal_preservation, preservation = prepare_publication()
    actual = {path.name for path in TARGET.iterdir() if path.is_file()}
    published = EXPECTED_PREPUBLICATION | {
        "publication-evidence-index.json",
        "validation-record.json",
    }
    if actual not in (EXPECTED_PREPUBLICATION, published):
        raise RuntimeError("PREPUBLICATION_SCOPE")
    commands = (
        (
            "python",
            "-m",
            "ruff",
            "check",
            "research/issue_1460_cross_task_adjudication.py",
            "tests/research/test_issue_1460_cross_task_adjudication.py",
        ),
        (
            "python",
            "-m",
            "pytest",
            "tests/research/test_issue_1460_cross_task_adjudication.py",
            "-q",
        ),
        ("python", "-m", "pytest", "-q"),
    )
    environment = {**os.environ, "PYTHONPATH": "src;."}
    rows = []
    for command in commands:
        result = subprocess.run(
            command,
            cwd=ENGINE,
            capture_output=True,
            text=True,
            env=environment,
            check=False,
        )
        rows.append(
            {
                "command": list(command),
                "returncode": result.returncode,
                "stderr_sha256": sha256_bytes(result.stderr.encode()),
                "stdout": result.stdout.strip(),
                "stdout_sha256": sha256_bytes(result.stdout.encode()),
            }
        )
    if any(row["returncode"] for row in rows):
        raise RuntimeError("PUBLICATION_VALIDATION")
    prior_validation_runs = 0
    if (TARGET / "validation-record.json").is_file():
        prior_validation_runs = load_json(TARGET / "validation-record.json").get(
            "publication_validation_runs", 1
        )
    write_json(
        "validation-record.json",
        {
            "preservation": preservation,
            "preseal_preservation": preseal_preservation,
            "publication_validation_runs": prior_validation_runs + 1,
            "result": "PASS",
            "rows": rows,
            "scientific_reruns": 0,
            "training_prefix_reopens": 0,
        },
    )
    write_json(
        "publication-evidence-index.json",
        _evidence_index({"publication-evidence-index.json"}),
    )
    verify_index(TARGET, "publication-evidence-index.json")
    print(
        canonical(
            {
                "publication_evidence_index": digest(
                    TARGET / "publication-evidence-index.json"
                ),
                "result": "ISSUE_1460_PUBLICATION_PASS",
                "validation": "PASS",
            }
        ).decode().strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "run", "preserve", "publish"))
    arguments = parser.parse_args()
    if arguments.mode == "preflight":
        authority, split_record, _, candidates = preflight(
            require_active_authority=True,
            require_exact_main=True,
            require_source_checkout=True,
        )
        print(
            canonical(
                {
                    "authority_comment": authority["selection_comment_id"],
                    "frozen_programs": len(candidates),
                    "result": "ISSUE_1460_PREFLIGHT_PASS",
                    "tasks": split_record["allowlist_count"],
                }
            ).decode().strip()
        )
    elif arguments.mode == "run":
        run()
    elif arguments.mode == "preserve":
        print(canonical(preserve()).decode().strip())
    else:
        publish()


if __name__ == "__main__":
    main()
