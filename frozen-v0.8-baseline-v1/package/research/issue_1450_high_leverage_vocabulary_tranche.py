"""Issue #1450 training-only six-case cross-task vocabulary proposal tranche."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, is_dataclass
from enum import Enum
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import time
from typing import Any, Callable

from arc_skill_engine._internal.candidate_confidence_v1 import Candidate, ColorSemantics
from arc_skill_engine._internal.candidate_review_v1 import description_length
from arc_skill_engine._internal.component_relation_v1 import search as component_relation
from arc_skill_engine._internal.geometric_completion_v1 import search as geometric_completion
from arc_skill_engine._internal.high_leverage_vocabulary_v1.programs import (
    RelativeOrderProgram,
    ShapeEquivalenceProgram,
    ShapeTransform,
)
from arc_skill_engine._internal.lane1_subcluster_v1 import search as relational
from arc_skill_engine._internal.local_rewrite_v1 import search as local_rewrite
from arc_skill_engine._internal.mass_rearrangement_v1 import search as mass_rearrangement
from arc_skill_engine._internal.sparse_edit_v1 import search as sparse_edit
from arc_skill_engine._internal.subgrid_extraction_v1 import search as subgrid_extraction
from arc_skill_engine._internal.topology_render_v1 import search as topology_render


ISSUE = 1450
ENGINE = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development")
ARTIFACT = Path(r"C:\tmp\arc-skill-engine-issue-1450-conceptarc-high-leverage-vocabulary-v1")
MAIN_COMMIT = "5fb3e035469388322b20fa8ac5f9856d34d1ac7d"
ISSUE_1443 = ENGINE / "research/artifacts/issue-1443-conceptarc-review-tranche-v1"
ISSUE_1448 = ENGINE / "research/artifacts/issue-1448-reflection-orbit-negative-corpus-v1"
RAW_1447 = ISSUE_1448 / "raw-issue-1447"
SOURCE_INDEX = ENGINE / "research/artifacts/issue-1431-conceptarc-development-v1/evidence-index.json"
ISSUE_1443_INDEX_SHA256 = "3c26105ec096b024d6a9d60ecbe21f605b7876425ae4f92047b8ac9a15704bf3"
ISSUE_1443_LEDGER_SHA256 = "0d56df71043a2e501205c483a44c18ef0a97a4b831e2ad589b3322b5676819af"
ISSUE_1443_AMBIGUITY_SHA256 = "76f3e2d925beeb7e2cb4a0182819eb1db643c7e59bf789ab98400a5898f778b8"
ISSUE_1448_INDEX_SHA256 = "f21da3120630317045a8543e305e4174bff6f42d344dfcf8cc07fed015251420"
RAW_1447_INDEX_SHA256 = "1f96d6e40143e0c46506fbfb38fea9b43ff5af570cf5dd23e8080805642a6b06"
RAW_1447_CUSTODY_SHA256 = "1334f6ff026cc5dff231d1c2a1c238a51617186f6e0d44b3fca27175658d764e"
SOURCE_INDEX_SHA256 = "3e32d65c9faecf0d574da38723e9915e1745c594740312a514362b53af9d03e1"
COHORT_TASKS = 128
SOURCE_CASE_SECONDS = 90.0
FAMILY_SECONDS = 120.0
MAX_CANDIDATES = 256
MAX_PROPOSALS = 8
MAX_RUN_SECONDS = 1200.0
QUARANTINED_TOKEN = "complete_least_frequent_reflection_orbit"
DEFERRED_TOKEN = "unary_tally"
SOURCE_CASES = (
    "corpus/AboveBelow/AboveBelow9.json",
    "corpus/ExtractObjects/ExtractObjects1.json",
    "corpus/FilledNotFilled/FilledNotFilled1.json",
    "corpus/SameDifferent/SameDifferent2.json",
    "corpus/SameDifferent/SameDifferent7.json",
    "corpus/TopBottom2D/TopBottom2D8.json",
)
AXES = (
    "COMPONENT_PARTITION_MODE",
    "SHAPE_EQUIVALENCE_TRANSFORM_SET",
    "EQUIVALENCE_CLASS_CARDINALITY_ACTION",
    "RELATIVE_ORDER_ACTION_COLOR_BINDING",
)

TrainingPair = tuple[list[list[int]], list[list[int]]]
FamilySearch = Callable[[tuple[TrainingPair, ...]], tuple[Any, ...]]


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise RuntimeError(f"OBJECT_REQUIRED:{path}")
    return value


def git_text(*arguments: str) -> str:
    return subprocess.run(
        ("git", *arguments),
        cwd=ENGINE,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def verify_index(root: Path, expected_sha256: str, name: str = "evidence-index.json") -> None:
    index_path = root / name
    if digest(index_path) != expected_sha256:
        raise RuntimeError(f"INDEX_IDENTITY:{index_path}")
    index = load_json(index_path)
    rows = index.get("rows")
    if not isinstance(rows, list) or index.get("self_excluding") is not True:
        raise RuntimeError(f"INDEX_SCHEMA:{index_path}")
    for row in rows:
        path = root / row["path"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{path}")


def authenticate_predecessors(expected_commit: str, require_clean: bool) -> dict[str, Any]:
    if git_text("rev-parse", "HEAD") != expected_commit:
        raise RuntimeError("ENGINE_COMMIT")
    if subprocess.run(
        ("git", "merge-base", "--is-ancestor", MAIN_COMMIT, expected_commit),
        cwd=ENGINE,
        check=False,
    ).returncode != 0:
        raise RuntimeError("AUTHORIZED_MAIN_NOT_ANCESTOR")
    if require_clean and git_text("status", "--porcelain=v1"):
        raise RuntimeError("WORKTREE_NOT_CLEAN")

    verify_index(ISSUE_1443, ISSUE_1443_INDEX_SHA256)
    if digest(ISSUE_1443 / "ten-case-adjudication-ledger.json") != ISSUE_1443_LEDGER_SHA256:
        raise RuntimeError("ISSUE_1443_LEDGER")
    if digest(ISSUE_1443 / "ambiguity-matrix.json") != ISSUE_1443_AMBIGUITY_SHA256:
        raise RuntimeError("ISSUE_1443_AMBIGUITY")
    verify_index(ISSUE_1448, ISSUE_1448_INDEX_SHA256, "publication-evidence-index.json")
    verify_index(RAW_1447, RAW_1447_INDEX_SHA256)
    if digest(RAW_1447 / "training-custody.json") != RAW_1447_CUSTODY_SHA256:
        raise RuntimeError("RAW_1447_CUSTODY")
    if digest(SOURCE_INDEX) != SOURCE_INDEX_SHA256:
        raise RuntimeError("SOURCE_INDEX")

    adjudication = load_json(ISSUE_1448 / "controller-adjudication.json")
    if (
        adjudication.get("formal_lifecycle") != "SPECIFIED"
        or adjudication.get("promotion_disposition")
        != "QUARANTINED_NEGATIVE_CORPUS_EVIDENCE"
    ):
        raise RuntimeError("REFLECTION_QUARANTINE")
    custody = load_json(RAW_1447 / "training-custody.json")
    if (
        custody.get("development_tasks") != COHORT_TASKS
        or custody.get("training_prefix_opens") != COHORT_TASKS
        or custody.get("development_test_input_bytes_read") != 0
        or custody.get("development_test_output_bytes_read") != 0
        or custody.get("protected_blob_opens") != 0
        or custody.get("protected_solver_runs") != 0
    ):
        raise RuntimeError("PREDECESSOR_CUSTODY")
    return {
        "authority_issue": ISSUE,
        "authorized_main_commit": MAIN_COMMIT,
        "cohort_tasks": COHORT_TASKS,
        "engine_commit": expected_commit,
        "issue_1443_evidence_index_sha256": ISSUE_1443_INDEX_SHA256,
        "issue_1448_publication_index_sha256": ISSUE_1448_INDEX_SHA256,
        "raw_issue_1447_evidence_index_sha256": RAW_1447_INDEX_SHA256,
        "raw_issue_1447_training_custody_sha256": RAW_1447_CUSTODY_SHA256,
        "reflection_promotion_disposition": adjudication["promotion_disposition"],
        "source_index_sha256": SOURCE_INDEX_SHA256,
    }


def read_training_only(path: Path) -> tuple[list[dict[str, Any]], int, str]:
    """Read through the train-array closing byte without requesting a suffix byte."""

    marker = b'{"train":'
    with path.open("rb", buffering=0) as source:
        if source.read(len(marker)) != marker:
            raise RuntimeError(f"TRAIN_FIRST_REQUIRED:{path}")
        value = bytearray()
        depth = 0
        in_string = False
        escaped = False
        while True:
            byte = source.read(1)
            if not byte:
                raise RuntimeError(f"TRAIN_ARRAY_TRUNCATED:{path}")
            value.extend(byte)
            character = byte[0]
            if in_string:
                if escaped:
                    escaped = False
                elif character == 0x5C:
                    escaped = True
                elif character == 0x22:
                    in_string = False
                continue
            if character == 0x22:
                in_string = True
            elif character in (0x5B, 0x7B):
                depth += 1
            elif character in (0x5D, 0x7D):
                depth -= 1
                if depth == 0:
                    break
        bytes_read = len(marker) + len(value)
    decoded = json.loads(value)
    if not isinstance(decoded, list) or not decoded:
        raise RuntimeError(f"TRAIN_PAIRS_REQUIRED:{path}")
    if any(not isinstance(pair, dict) or set(pair) != {"input", "output"} for pair in decoded):
        raise RuntimeError(f"TRAIN_PAIR_SCHEMA:{path}")
    return decoded, bytes_read, sha256_bytes(marker + value)


def source_path(corpus_path: str) -> Path:
    relative = PurePosixPath(corpus_path)
    if relative.is_absolute() or relative.parts[0] != "corpus" or ".." in relative.parts:
        raise RuntimeError(f"SOURCE_PATH:{corpus_path}")
    destination = SOURCE.joinpath(*relative.parts[1:]).resolve()
    if SOURCE.resolve() not in destination.parents:
        raise RuntimeError(f"SOURCE_ESCAPE:{corpus_path}")
    return destination


def authenticate_source_metadata() -> None:
    custody = load_json(RAW_1447 / "training-custody.json")
    indexed = {row["path"]: row for row in load_json(SOURCE_INDEX)["rows"]}
    if len(custody["rows"]) != COHORT_TASKS:
        raise RuntimeError("COHORT_POPULATION")
    for row in custody["rows"]:
        relative = row["path"].removeprefix("corpus/")
        index_row = indexed.get(f"development/{relative}")
        path = source_path(row["path"])
        if (
            index_row is None
            or index_row["bytes"] != row["prior_full_bytes"]
            or index_row["sha256"] != row["prior_full_sha256"]
            or not path.is_file()
            or path.stat().st_size != row["prior_full_bytes"]
        ):
            raise RuntimeError(f"SOURCE_METADATA:{row['path']}")


def load_training_projection() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    predecessor = load_json(RAW_1447 / "training-custody.json")
    projection = []
    rows = []
    for member in sorted(predecessor["rows"], key=lambda row: row["path"]):
        path = source_path(member["path"])
        pairs, bytes_read, prefix_sha256 = read_training_only(path)
        if (
            bytes_read >= member["prior_full_bytes"]
            or prefix_sha256 != member["training_prefix_sha256"]
            or len(pairs) != member["training_pair_count"]
        ):
            raise RuntimeError(f"TRAINING_PREFIX_IDENTITY:{member['path']}")
        projection.append(
            {
                "blob": member["blob"],
                "group": member["group"],
                "pairs": pairs,
                "path": member["path"],
            }
        )
        rows.append(
            {
                "blob": member["blob"],
                "path": member["path"],
                "prior_full_bytes": member["prior_full_bytes"],
                "prior_full_sha256": member["prior_full_sha256"],
                "test_suffix_bytes_unread": member["prior_full_bytes"] - bytes_read,
                "training_pair_count": len(pairs),
                "training_prefix_bytes_read": bytes_read,
                "training_prefix_sha256": prefix_sha256,
            }
        )
    if len(projection) != COHORT_TASKS or len({row["path"] for row in projection}) != COHORT_TASKS:
        raise RuntimeError("PROJECTION_POPULATION")
    return projection, {
        "authority_issue": ISSUE,
        "development_tasks": COHORT_TASKS,
        "development_test_input_bytes_read": 0,
        "development_test_output_bytes_read": 0,
        "protected_blob_opens": 0,
        "protected_solver_runs": 0,
        "rows": rows,
        "training_prefix_opens": COHORT_TASKS,
    }


TRANSFORM_GROUPS = (
    frozenset({ShapeTransform.IDENTITY}),
    frozenset(
        {
            ShapeTransform.IDENTITY,
            ShapeTransform.ROTATE_90,
            ShapeTransform.ROTATE_180,
            ShapeTransform.ROTATE_270,
        }
    ),
    frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_ROWS}),
    frozenset({ShapeTransform.IDENTITY, ShapeTransform.REFLECT_COLUMNS}),
    frozenset(ShapeTransform),
)


def safe_high_leverage(training_pairs: tuple[TrainingPair, ...]) -> tuple[Any, ...]:
    """Enumerate only relative-order and shape-equivalence programs; never unary tally."""

    if not training_pairs:
        return ()
    colors = sorted(
        {
            cell
            for source, target in training_pairs
            for grid in (source, target)
            for row in grid
            for cell in row
        }
    )
    candidates: list[Any] = []
    for mode in ("foreground", "monochrome"):
        for selector in ("top", "bottom"):
            for action in ("delete", "extract", "retain", "recolor_all_to_selected"):
                candidates.append(RelativeOrderProgram(mode, selector, action))
            for color in colors:
                candidates.append(RelativeOrderProgram(mode, selector, "recolor_selected", color))
        for transforms in TRANSFORM_GROUPS:
            for selector in ("singleton", "repeated"):
                for action in ("delete", "extract", "retain"):
                    candidates.append(ShapeEquivalenceProgram(mode, transforms, selector, action))
    exact = []
    seen: set[str] = set()
    for program in candidates:
        if program.structural_key in seen:
            continue
        seen.add(program.structural_key)
        try:
            if all(
                tuple(tuple(row) for row in program.evaluate(source))
                == tuple(tuple(row) for row in target)
                for source, target in training_pairs
            ):
                exact.append(program)
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    return tuple(sorted(exact, key=lambda program: program.structural_key))


SAFE_FAMILIES: tuple[tuple[str, FamilySearch], ...] = (
    ("relational", relational),
    ("sparse_edit", sparse_edit),
    ("subgrid_extraction", subgrid_extraction),
    ("topology_render", topology_render),
    ("geometric_completion", geometric_completion),
    ("component_relation", component_relation),
    ("mass_rearrangement", mass_rearrangement),
    ("local_rewrite", local_rewrite),
    ("high_leverage_vocabulary", safe_high_leverage),
)


def color_semantics(family: str, structural_key: str) -> ColorSemantics:
    relational_prefixes = (
        "high_leverage:relative_order:",
        "high_leverage:shape_equivalence:",
        "relative_order:",
        "shape_equivalence:",
        "relational:",
    )
    if (
        family in {"relational", "high_leverage_vocabulary"}
        and structural_key.startswith(relational_prefixes)
        and ":recolor_selected:" not in structural_key
    ):
        return ColorSemantics.RELATIONAL
    return ColorSemantics.FIXED_OR_UNDECLARED


def safe_search_candidates(training_pairs: tuple[TrainingPair, ...]) -> tuple[Candidate, ...]:
    result = []
    seen: set[str] = set()
    for family, search in SAFE_FAMILIES:
        try:
            programs = search(training_pairs)
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        for program in programs:
            candidate = Candidate(family, program, color_semantics(family, program.structural_key))
            if candidate.identity not in seen:
                seen.add(candidate.identity)
                result.append(candidate)
    if any(
        QUARANTINED_TOKEN in candidate.identity or DEFERRED_TOKEN in candidate.identity
        for candidate in result
    ):
        raise RuntimeError("EXCLUDED_CANDIDATE_ENUMERATED")
    return tuple(sorted(result, key=lambda candidate: candidate.identity))


def axis_names(structural_key: str) -> tuple[str, ...]:
    axes = []
    if ":foreground" in structural_key or ":monochrome" in structural_key:
        axes.append("COMPONENT_PARTITION_MODE")
    if "shape_equivalence" in structural_key:
        axes.append("SHAPE_EQUIVALENCE_TRANSFORM_SET")
    if any(token in structural_key for token in (":singleton:", ":repeated:")):
        axes.append("EQUIVALENCE_CLASS_CARDINALITY_ACTION")
    if "relative_order" in structural_key:
        axes.append("RELATIVE_ORDER_ACTION_COLOR_BINDING")
    return tuple(axes)


def primary_axis(structural_key: str) -> str:
    axes = axis_names(structural_key)
    if "SHAPE_EQUIVALENCE_TRANSFORM_SET" in axes:
        return "SHAPE_EQUIVALENCE_TRANSFORM_SET"
    if "RELATIVE_ORDER_ACTION_COLOR_BINDING" in axes:
        return "RELATIVE_ORDER_ACTION_COLOR_BINDING"
    if axes:
        return axes[0]
    return "COMPONENT_PARTITION_MODE"


def prior_ambiguous_rows() -> dict[str, dict[str, Any]]:
    rows = load_json(ISSUE_1443 / "ten-case-adjudication-ledger.json")["rows"]
    selected = {
        row["path"].replace("development/", "corpus/", 1): row
        for row in rows
        if row["disposition"] == "IRREDUCIBLY_AMBIGUOUS_TRAINING_ONLY"
    }
    if set(selected) != set(SOURCE_CASES):
        raise RuntimeError("SOURCE_CASE_ALLOWLIST")
    return selected


def corpus_key_index() -> dict[str, tuple[str, ...]]:
    result: dict[str, list[str]] = defaultdict(list)
    for manifest_path in sorted(ENGINE.glob("corpus/candidate-v*/release-manifest.json")):
        manifest = load_json(manifest_path)
        for member in manifest["members"]:
            record_path = ENGINE / member["path"]
            record = load_json(record_path)
            result[record["program"]["structural_key"]].append(
                record_path.relative_to(ENGINE).as_posix()
            )
    return {key: tuple(sorted(paths)) for key, paths in result.items()}


def normalize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (frozenset, set, tuple, list)):
        return [normalize(item) for item in sorted(value, key=str)]
    if isinstance(value, dict):
        return {str(key): normalize(item) for key, item in value.items()}
    return value


def program_parameters(candidate: Candidate) -> dict[str, Any]:
    if is_dataclass(candidate.program):
        return normalize(asdict(candidate.program))
    return {"structural_key": candidate.structural_key}


def reconstruct_candidates(
    projection: dict[str, dict[str, Any]],
) -> tuple[dict[str, Candidate], dict[str, set[str]], list[dict[str, Any]]]:
    prior = prior_ambiguous_rows()
    candidates: dict[str, Candidate] = {}
    sources: dict[str, set[str]] = defaultdict(set)
    ledger = []
    for path in SOURCE_CASES:
        started = time.monotonic()
        pairs = tuple((pair["input"], pair["output"]) for pair in projection[path]["pairs"])
        observed = safe_search_candidates(pairs)
        elapsed = time.monotonic() - started
        if elapsed > SOURCE_CASE_SECONDS or len(observed) > MAX_CANDIDATES:
            ledger.append(
                {
                    "candidate_count": len(observed),
                    "disposition": "TIMED_OUT" if elapsed > SOURCE_CASE_SECONDS else "EXHAUSTED",
                    "elapsed_seconds": elapsed,
                    "path": path,
                    "reason": "SOURCE_CASE_BUDGET",
                }
            )
            continue
        expected = {row["candidate_identity"] for row in prior[path]["candidates"]}
        actual = {candidate.identity for candidate in observed}
        if actual != expected:
            raise RuntimeError(f"CANDIDATE_RECONSTRUCTION:{path}")
        for candidate in observed:
            candidates.setdefault(candidate.identity, candidate)
            sources[candidate.identity].add(path)
        ledger.append(
            {
                "candidate_count": len(observed),
                "elapsed_seconds": elapsed,
                "path": path,
                "reconstruction": "EXACT",
            }
        )
    return candidates, sources, ledger


def grid_hash(value: Any) -> str:
    return sha256_bytes(canonical(tuple(tuple(row) for row in value)))


def evaluate_pair(candidate: Candidate, pair: dict[str, Any]) -> dict[str, Any]:
    source = pair["input"]
    target = tuple(tuple(row) for row in pair["output"])
    try:
        actual = tuple(tuple(row) for row in candidate.program.evaluate(source))
    except (IndexError, KeyError, TypeError, ValueError) as error:
        return {
            "exception": f"{type(error).__name__}:{error}",
            "input_sha256": grid_hash(source),
            "output_sha256": grid_hash(target),
            "status": "REJECTED_OR_ERROR",
        }
    return {
        "actual_sha256": grid_hash(actual),
        "input_sha256": grid_hash(source),
        "output_sha256": grid_hash(target),
        "status": "EXACT" if actual == target else "MISMATCH",
    }


def evaluate_candidate(
    candidate: Candidate,
    projection: list[dict[str, Any]],
    source_paths: set[str],
    corpus_paths: tuple[str, ...],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    exact_tasks = []
    positive_examples = []
    counterexamples = []
    task_statuses = Counter()
    for task in projection:
        pairs = [evaluate_pair(candidate, pair) for pair in task["pairs"]]
        exact = all(row["status"] == "EXACT" for row in pairs)
        status = "EXACT" if exact else (
            "MISMATCH" if any(row["status"] == "MISMATCH" for row in pairs) else "REJECTED_OR_ERROR"
        )
        task_statuses[status] += 1
        if exact:
            exact_tasks.append(task["path"])
            for index, row in enumerate(pairs):
                positive_examples.append(
                    {
                        "input_sha256": row["input_sha256"],
                        "output_sha256": row["output_sha256"],
                        "pair_index": index,
                        "provenance": "TRAINING_ONLY_HASH_REFERENCE",
                        "task_path": task["path"],
                    }
                )
        elif len(counterexamples) < 8:
            first = next(row for row in pairs if row["status"] != "EXACT")
            counterexamples.append(
                {
                    **first,
                    "pair_index": pairs.index(first),
                    "provenance": "TRAINING_ONLY_HASH_REFERENCE",
                    "task_path": task["path"],
                }
            )
    source_exact = sorted(set(exact_tasks) & set(SOURCE_CASES))
    independent = sorted(set(exact_tasks) - set(SOURCE_CASES))
    shared_source = sorted(set(source_exact) - source_paths)
    return (
        {
            "axes": list(axis_names(candidate.structural_key)),
            "candidate_identity": candidate.identity,
            "candidate_module": type(candidate.program).__module__,
            "candidate_class": type(candidate.program).__name__,
            "corpus_record_paths": list(corpus_paths),
            "exact_task_count": len(exact_tasks),
            "exact_task_paths": sorted(exact_tasks),
            "independent_exact_task_count": len(independent),
            "independent_exact_task_paths": independent,
            "primary_axis": primary_axis(candidate.structural_key),
            "program_parameters": program_parameters(candidate),
            "shared_source_exact_paths": shared_source,
            "source_paths": sorted(source_paths),
            "structural_key": candidate.structural_key,
            "task_status_counts": dict(sorted(task_statuses.items())),
        },
        positive_examples,
        counterexamples,
    )


def candidate_rank(row: dict[str, Any]) -> tuple[int, int, int]:
    return (
        row["independent_exact_task_count"],
        len(row["shared_source_exact_paths"]),
        -description_length(row["structural_key"]),
    )


def select_proposal_candidates(rows: list[dict[str, Any]]) -> set[str]:
    selected: set[str] = set()
    for axis in AXES:
        eligible = [
            row
            for row in rows
            if axis in row["axes"]
            and not row["corpus_record_paths"]
            and (
                row["independent_exact_task_count"] > 0
                or len(row["shared_source_exact_paths"]) > 0
            )
        ]
        if not eligible:
            continue
        best_rank = max(candidate_rank(row) for row in eligible)
        winners = [row for row in eligible if candidate_rank(row) == best_rank]
        if len(winners) == 1:
            selected.add(winners[0]["candidate_identity"])
    return set(sorted(selected)[:MAX_PROPOSALS])


def proposal_definition(row: dict[str, Any]) -> str:
    name = row["candidate_class"]
    parameters = row["program_parameters"]
    if name == "ShapeEquivalenceProgram":
        return (
            "Partition the grid into components using the declared component mode; group "
            "normalized shapes under the declared transform set; select equivalence classes "
            "by declared cardinality; then apply the declared relational action. "
            f"Parameters: {parameters}."
        )
    if name == "RelativeOrderProgram":
        return (
            "Partition the grid using the declared component mode, identify the unique strict "
            "top/bottom component by row intervals, and apply the declared relational action. "
            f"Parameters: {parameters}."
        )
    if name == "ExtractionProgram":
        return (
            "Select a component by the declared relational extraction strategy and return its "
            f"bounding subgrid. Parameters: {parameters}."
        )
    if name == "ComponentRelationProgram":
        return (
            "Select components satisfying all declared relational predicates and apply the "
            f"declared component action. Parameters: {parameters}."
        )
    return (
        "Execute the existing private deterministic program identified by the exact structural "
        f"key `{row['structural_key']}` without widening its behavior."
    )


def proposal_record(
    row: dict[str, Any],
    positives: list[dict[str, Any]],
    counterexamples: list[dict[str, Any]],
) -> dict[str, Any]:
    if len(positives) < 3 or len(counterexamples) < 2:
        raise RuntimeError(f"PROPOSAL_EXAMPLE_COVERAGE:{row['candidate_identity']}")
    identity_hash = sha256_bytes(row["candidate_identity"].encode("utf-8"))[:16]
    return {
        "candidate_corpus_tasks": row["exact_task_paths"],
        "candidate_identity": row["candidate_identity"],
        "complexity_cost": description_length(row["structural_key"]),
        "counterexamples": counterexamples[:2],
        "definition": proposal_definition(row),
        "failure_behavior": (
            "Reject by the existing program's governed ValueError/structural failure when "
            "selection is absent, non-unique, conflicting, or would make no valid change."
        ),
        "independent_exact_task_paths": row["independent_exact_task_paths"],
        "lifecycle": "PROPOSED",
        "namespaced_id": f"proposal.program.existing_private.{identity_hash}.v1",
        "non_goals": [
            "task-ID-conditioned behavior",
            "fixed-coordinate shortcuts",
            "semantic widening of the existing private implementation",
            "runtime emission, corpus admission, or solver integration",
        ],
        "positive_examples": positives[:3],
        "preconditions": [
            "rectangular non-empty integer grid",
            "the declared relational selector is unique and applicable",
            "the existing private program completes without structural failure",
        ],
        "recommendation": "MACRO_OR_PROGRAM",
        "relation_to_existing_vocabulary": (
            "Reuses an existing private deterministic program implementation with no exact "
            "official corpus-record binding; this proposal governs reuse and creates no new code."
        ),
        "source_cases": row["source_paths"],
        "structural_key": row["structural_key"],
        "typed_input": "Grid[int]",
        "typed_output": "Grid[int]",
    }


def classify_cases(
    support_rows: list[dict[str, Any]], selected: set[str], reconstruction: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    reconstructed = {row["path"]: row for row in reconstruction}
    result = []
    for path in SOURCE_CASES:
        if reconstructed[path].get("reconstruction") != "EXACT":
            result.append(reconstructed[path])
            continue
        candidates = [row for row in support_rows if path in row["source_paths"]]
        selected_here = [row for row in candidates if row["candidate_identity"] in selected]
        reusable = [
            row
            for row in candidates
            if row["corpus_record_paths"]
            and (
                row["independent_exact_task_count"] > 0
                or len(row["shared_source_exact_paths"]) > 0
            )
        ]
        if len(selected_here) == 1:
            disposition = "PROPOSE_SHARED_PROGRAM_OR_MACRO"
            reason = "UNIQUE_AXIS_WINNER_WITH_CROSS_TASK_SUPPORT"
            preferred = selected_here[0]["candidate_identity"]
        elif not selected_here and len(reusable) == 1:
            disposition = "REUSE_EXISTING_VOCABULARY"
            reason = "UNIQUE_EXISTING_CORPUS_REUSE_WITH_CROSS_TASK_SUPPORT"
            preferred = reusable[0]["candidate_identity"]
        else:
            disposition = "IRREDUCIBLY_AMBIGUOUS_TRAINING_ONLY"
            reason = "NO_UNIQUE_SUPPORTED_AXIS_WINNER"
            preferred = None
        result.append(
            {
                "candidate_count": len(candidates),
                "disposition": disposition,
                "path": path,
                "preferred_candidate_identity": preferred,
                "reason": reason,
            }
        )
    return result


def write_json(root: Path, name: str, value: object) -> None:
    (root / name).write_bytes(canonical(value))


def write_index(root: Path) -> str:
    rows = [
        {"bytes": path.stat().st_size, "path": path.name, "sha256": digest(path)}
        for path in sorted(root.iterdir(), key=lambda item: item.name)
        if path.is_file() and path.name != "evidence-index.json"
    ]
    write_json(
        root,
        "evidence-index.json",
        {"rows": rows, "self_excluding": True, "verification_errors": 0},
    )
    return digest(root / "evidence-index.json")


def preflight(expected_commit: str) -> None:
    authority = authenticate_predecessors(expected_commit, require_clean=False)
    authenticate_source_metadata()
    if ARTIFACT.exists():
        raise RuntimeError("ARTIFACT_ALREADY_EXISTS")
    if len(prior_ambiguous_rows()) != len(SOURCE_CASES):
        raise RuntimeError("SOURCE_CASES")
    print(canonical({**authority, "result": "PREFLIGHT_PASS"}).decode().strip())


def run(expected_commit: str) -> None:
    authority = authenticate_predecessors(expected_commit, require_clean=True)
    authenticate_source_metadata()
    if ARTIFACT.exists():
        raise RuntimeError("ARTIFACT_ALREADY_EXISTS")
    ARTIFACT.mkdir(parents=False)
    write_json(
        ARTIFACT,
        "training-prefix-boundary-marker.json",
        {
            **authority,
            "boundary_count": 1,
            "candidate_execution_authorized": True,
            "development_test_access_authorized": False,
            "protected_access_authorized": False,
            "reflection_orbit_execution_authorized": False,
            "training_prefix_open_ceiling": COHORT_TASKS,
            "unary_tally_execution_authorized": False,
        },
    )
    started = time.monotonic()
    try:
        projection, custody = load_training_projection()
        by_path = {row["path"]: row for row in projection}
        candidates, sources, reconstruction = reconstruct_candidates(by_path)
        corpus_index = corpus_key_index()
        support_rows = []
        positive_map = {}
        counterexample_map = {}
        family_started: dict[str, float] = {}
        for identity in sorted(candidates):
            if time.monotonic() - started > MAX_RUN_SECONDS:
                raise RuntimeError("OVERALL_RUN_TIMEOUT")
            candidate = candidates[identity]
            axis = primary_axis(candidate.structural_key)
            family_started.setdefault(axis, time.monotonic())
            if time.monotonic() - family_started[axis] > FAMILY_SECONDS:
                support_rows.append(
                    {
                        "axes": list(axis_names(candidate.structural_key)),
                        "candidate_identity": identity,
                        "disposition": "TIMED_OUT",
                        "primary_axis": axis,
                        "source_paths": sorted(sources[identity]),
                        "structural_key": candidate.structural_key,
                    }
                )
                continue
            row, positives, counterexamples = evaluate_candidate(
                candidate,
                projection,
                sources[identity],
                corpus_index.get(candidate.structural_key, ()),
            )
            support_rows.append(row)
            positive_map[identity] = positives
            counterexample_map[identity] = counterexamples
        complete_rows = [row for row in support_rows if "exact_task_count" in row]
        selected = select_proposal_candidates(complete_rows)
        proposals = [
            proposal_record(row, positive_map[row["candidate_identity"]], counterexample_map[row["candidate_identity"]])
            for row in complete_rows
            if row["candidate_identity"] in selected
        ]
        case_rows = classify_cases(complete_rows, selected, reconstruction)
        if len(case_rows) != len(SOURCE_CASES) or len({row["path"] for row in case_rows}) != len(SOURCE_CASES):
            raise RuntimeError("CASE_RESULT_POPULATION")

        axes = [
            {
                "axis": axis,
                "candidate_identities": sorted(
                    row["candidate_identity"] for row in support_rows if axis in row["axes"]
                ),
                "source_paths": sorted(
                    {
                        path
                        for row in support_rows
                        if axis in row["axes"]
                        for path in row["source_paths"]
                    }
                ),
            }
            for axis in AXES
        ]
        subtraction = [
            {
                "candidate_class": row.get("candidate_class"),
                "candidate_identity": row["candidate_identity"],
                "corpus_record_paths": row.get("corpus_record_paths", []),
                "disposition": (
                    "EXISTING_CORPUS_REUSE"
                    if row.get("corpus_record_paths")
                    else "EXISTING_PRIVATE_PROGRAM_NOT_GOVERNED"
                ),
                "new_implementation": False,
                "structural_key": row["structural_key"],
            }
            for row in support_rows
        ]
        negatives = [
            {"candidate_identity": identity, "rows": rows}
            for identity, rows in sorted(counterexample_map.items())
        ]
        dispositions = Counter(row["disposition"] for row in case_rows)
        rejection_reasons = Counter(row["reason"] for row in case_rows)
        files = {
            "authority-authentication.json": authority,
            "training-custody.json": custody,
            "source-case-candidate-reconstruction.json": {"rows": reconstruction},
            "six-case-ledger.json": {"rows": case_rows},
            "existing-vocabulary-subtraction-ledger.json": {"rows": subtraction},
            "ambiguity-axis-matrix.json": {"axis_count": len(AXES), "rows": axes},
            "cross-task-support-matrix.json": {
                "candidate_count": len(support_rows),
                "cohort_tasks": COHORT_TASKS,
                "rows": support_rows,
            },
            "negative-counterexample-ledger.json": {"rows": negatives},
            "proposal-dossier.json": {
                "admission_authorized": False,
                "implementation_authorized": False,
                "proposal_count": len(proposals),
                "rows": proposals,
                "runtime_emission_authorized": False,
            },
            "rejection-taxonomy.json": {
                "dispositions": dict(sorted(dispositions.items())),
                "reasons": dict(sorted(rejection_reasons.items())),
            },
            "prioritized-next-queue.json": {
                "rows": sorted(
                    case_rows,
                    key=lambda row: (
                        row["disposition"] != "PROPOSE_SHARED_PROGRAM_OR_MACRO",
                        row["path"],
                    ),
                )
            },
            "zero-effects.json": {
                "corpus_changes": 0,
                "development_test_input_bytes_read": 0,
                "development_test_output_bytes_read": 0,
                "hosted_model_calls": 0,
                "implementation_bindings": 0,
                "implementation_changes": 0,
                "lifecycle_advancements": 0,
                "macro_changes": 0,
                "new_proposals_admitted": 0,
                "persistent_runtime_format_changes": 0,
                "primitive_changes": 0,
                "protected_blob_opens": 0,
                "protected_solver_runs": 0,
                "public_api_changes": 0,
                "reflection_orbit_candidate_executions": 0,
                "runtime_emissions": 0,
                "solver_changes": 0,
                "specification_changes": 0,
                "tally_changes": 0,
                "unary_tally_candidate_executions": 0,
            },
            "terminal-summary.json": {
                "authority_issue": ISSUE,
                "classified_cases": len(case_rows),
                "classification_counts": dict(sorted(dispositions.items())),
                "cohort_tasks": COHORT_TASKS,
                "development_test_input_bytes_read": 0,
                "development_test_output_bytes_read": 0,
                "elapsed_seconds": time.monotonic() - started,
                "engine_commit": expected_commit,
                "hosted_model_calls": 0,
                "new_proposal_count": len(proposals),
                "protected_blob_opens": 0,
                "protected_solver_runs": 0,
                "reflection_orbit_candidate_executions": 0,
                "scientific_claim": "NONE_TRAINING_ONLY_PROPOSAL_EVIDENCE",
                "silent_failures": 0,
                "status": "COMPLETE_WITH_FINDINGS",
                "training_prefix_boundary_count": 1,
                "training_prefix_opens": COHORT_TASKS,
                "unary_tally_candidate_executions": 0,
            },
        }
        for name, value in files.items():
            write_json(ARTIFACT, name, value)
        index_sha256 = write_index(ARTIFACT)
    except Exception as error:
        write_json(
            ARTIFACT,
            "terminal-failure.json",
            {
                "error": f"{type(error).__name__}:{error}",
                "no_retry": True,
                "status": "DECISION_REQUIRED",
                "training_prefix_boundary_count": 1,
            },
        )
        write_index(ARTIFACT)
        raise
    print(
        canonical(
            {
                "cases": len(case_rows),
                "evidence_index_sha256": index_sha256,
                "proposals": len(proposals),
                "result": "SIX_CASE_CROSS_TASK_VOCABULARY_TRANCHE_COMPLETE",
            }
        ).decode().strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "run"))
    parser.add_argument("--expected-commit", required=True)
    arguments = parser.parse_args()
    if arguments.command == "preflight":
        preflight(arguments.expected_commit)
    else:
        run(arguments.expected_commit)


if __name__ == "__main__":
    main()
