"""Issue #1472 one-run, training-only direct-analysis session.

This private research adapter keeps the eleven bounded training prefixes in one
process.  Candidate programs are inert JSON compositions over already governed
executors; arbitrary source execution and test-suffix reads are absent.
"""

from __future__ import annotations

from collections import Counter, deque
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path, PurePosixPath
import time
from typing import Any

from arc_skill_engine._internal.subgrid_extraction_v1 import ExtractionProgram
from research import issue_1463_existing_vocabulary_synthesis as vocabulary
from research import issue_1467_semantic_recovery as predecessor
from research.issue_1458_training_exact_program_recovery import build_scene


ISSUE = 1472
OWNER = "moflaherty"
SELECTION_COMMENT_ID = 5300043628
SELECTION = (
    "AUTHORIZE ISSUE 1472 OVERNIGHT MAX-REASONING GOAL-MODE DIRECT PUZZLE "
    "ANALYSIS AND VOCABULARY RECOVERY — OPTION_1"
)
BASELINE = "ed226562a13ea4f1a152e1aadef76908030a4a0a"
GOAL_OBJECTIVE = (
    "Analyze all eleven allowlisted training tasks directly; recover the "
    "lowest-description-length relational programs expressible with the governed "
    "vocabulary; deterministically prove every claimed program on all visible "
    "training pairs; move past stalled tasks; factor recurring exact or "
    "well-supported representation gaps into review-only proposals; publish a "
    "complete bounded dossier and reviewed PR without accessing protected data or "
    "integrating semantics."
)
ENGINE = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development")
TARGET = ENGINE / "research/artifacts/issue-1472-direct-analysis-v1"
PREDECESSOR = ENGINE / "research/artifacts/issue-1467-semantic-recovery-v1"
TASKS = (
    "corpus/ExtendToBoundary/ExtendToBoundary2.json",
    "corpus/ExtendToBoundary/ExtendToBoundary3.json",
    "corpus/ExtendToBoundary/ExtendToBoundary4.json",
    "corpus/ExtendToBoundary/ExtendToBoundary6.json",
    "corpus/ExtendToBoundary/ExtendToBoundary7.json",
    "corpus/ExtendToBoundary/ExtendToBoundary10.json",
    "corpus/FilledNotFilled/FilledNotFilled4.json",
    "corpus/FilledNotFilled/FilledNotFilled5.json",
    "corpus/FilledNotFilled/FilledNotFilled6.json",
    "corpus/FilledNotFilled/FilledNotFilled7.json",
    "corpus/FilledNotFilled/FilledNotFilled10.json",
)
PROHIBITED_TASKS = frozenset(
    {
        "corpus/ExtendToBoundary/ExtendToBoundary1.json",
        "corpus/ExtendToBoundary/ExtendToBoundary5.json",
        "corpus/ExtendToBoundary/ExtendToBoundary8.json",
        "corpus/ExtendToBoundary/ExtendToBoundary9.json",
        "corpus/FilledNotFilled/FilledNotFilled1.json",
        "corpus/FilledNotFilled/FilledNotFilled2.json",
        "corpus/FilledNotFilled/FilledNotFilled3.json",
        "corpus/FilledNotFilled/FilledNotFilled8.json",
        "corpus/FilledNotFilled/FilledNotFilled9.json",
    }
)
ALLOWED_DISPOSITIONS = {
    "TRAINING_EXACT_EXISTING_VOCABULARY_PROGRAM_PROPOSED",
    "TRAINING_EXACT_EXISTING_VOCABULARY_AMBIGUOUS_QUARANTINED",
    "BOUNDED_DIRECT_ANALYSIS_GAP_RECORDED",
    "NEW_VOCABULARY_PROPOSAL_REQUIRED",
    "ONTOLOGY_DECISION_REQUIRED",
}
MAX_CANDIDATES_PER_TASK = 4
MAX_PROGRAM_DEPTH = 16
MAX_PROPOSALS = 8
FIRST_PASS_SECONDS = 1200.0
REVISIT_SECONDS = 600.0
WALL_SECONDS = 28800.0
EXPECTED_1467_INDEX = "06fc3f01fc949e2616b9a1de49009bf8445351c4ebe0f040c253db2d67dbb525"
EXPECTED_1467_PUBLICATION_INDEX = "febff27b158af5e6e32933db7e3c89f67112ad0f444a05251db65d0cc6764db1"
Grid = list[list[int]]
Point = tuple[int, int]


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def write_json(name: str, value: object) -> None:
    path = TARGET / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def verified_authority_record() -> dict[str, Any]:
    """Return the independently verified, immutable Issue #1472 authority."""
    return {
        "authority_issue": ISSUE,
        "baseline_commit": BASELINE,
        "frozen_issue_1470_lane": {
            "expected_issue_state": "OPEN",
            "expected_pr_state": "OPEN",
            "expected_remote_head": "f8b36091c3541da0ac76182867b7949e8befcf94",
            "expected_scientific_index": (
                "78a3803311921c02b19bf4739a91aec5a3e54b1bffc91800c0d70d237130a3f1"
            ),
            "expected_unresolved_threads": [
                "PRRT_kwDOTVQaaM6ZdRHJ",
                "PRRT_kwDOTVQaaM6ZdRHM",
                "PRRT_kwDOTVQaaM6ZdRHN",
            ],
            "inspection_operations": 0,
            "mutation_operations": 0,
            "preservation_method": (
                "isolated-worktree noninterference; no command targeted PR #1471, "
                "Issue #1470, or its worktree"
            ),
            "source": "Issue #1472 governed incident snapshot",
        },
        "governed_main_at_authentication": BASELINE,
        "issue_comment_count": 1,
        "issue_state": "OPEN",
        "owner": OWNER,
        "selection": SELECTION,
        "selection_comment_author_association": "OWNER",
        "selection_comment_id": SELECTION_COMMENT_ID,
        "selection_is_sole_owner_comment": True,
        "worktree_branch": "agent/issue-1472-option1",
        "worktree_initial_commit": BASELINE,
    }


def authenticate_authority(value: object) -> dict[str, Any]:
    """Reject model-supplied authority unless it exactly matches verified state."""
    expected = verified_authority_record()
    if value != expected:
        raise ValueError("authority authentication")
    return expected


def source_path(corpus_path: str) -> Path:
    relative = PurePosixPath(corpus_path)
    if (
        relative.is_absolute()
        or not relative.parts
        or relative.parts[0] != "corpus"
        or ".." in relative.parts
        or corpus_path not in TASKS
    ):
        raise RuntimeError("SOURCE_ALLOWLIST")
    result = SOURCE.joinpath(*relative.parts[1:]).resolve()
    if SOURCE.resolve() not in result.parents:
        raise RuntimeError("SOURCE_ESCAPE")
    return result


def verify_index(root: Path, name: str, expected: str) -> None:
    path = root / name
    if digest(path) != expected:
        raise RuntimeError(f"INDEX_IDENTITY:{name}")
    index = load_json(path)
    if index.get("self_excluding") is not True or index.get("verification_errors") != 0:
        raise RuntimeError(f"INDEX_SCHEMA:{name}")
    for row in index.get("rows", []):
        member = root / row["path"]
        if member.stat().st_size != row["bytes"] or digest(member) != row["sha256"]:
            raise RuntimeError(f"INDEX_MEMBER:{name}:{row['path']}")


def bounded_training_read(
    path: Path, expected: dict[str, Any]
) -> tuple[list[dict[str, Any]], bytes]:
    """Request exactly the predecessor-authenticated prefix length and no suffix byte."""

    expected_bytes = expected["training_prefix_bytes_read"]
    with path.open("rb", buffering=0) as source:
        prefix = source.read(expected_bytes)
    if len(prefix) != expected_bytes or sha256_bytes(prefix) != expected["training_prefix_sha256"]:
        raise RuntimeError(f"TRAINING_PREFIX_IDENTITY:{expected['path']}")
    marker = b'{"train":'
    if not prefix.startswith(marker) or not prefix.endswith(b"]"):
        raise RuntimeError(f"TRAINING_PREFIX_BOUNDARY:{expected['path']}")
    pairs = json.loads(prefix[len(marker) :])
    if (
        not isinstance(pairs, list)
        or len(pairs) != expected["training_pair_count"]
        or any(not isinstance(pair, dict) or set(pair) != {"input", "output"} for pair in pairs)
    ):
        raise RuntimeError(f"TRAINING_PREFIX_SCHEMA:{expected['path']}")
    return pairs, prefix


def background(grid: Grid) -> int:
    if any(0 in row for row in grid):
        return 0
    return Counter(cell for row in grid for cell in row).most_common(1)[0][0]


def components(grid: Grid, *, monochrome: bool = True) -> tuple[frozenset[Point], ...]:
    bg = background(grid)
    remaining = {
        (row, column)
        for row, values in enumerate(grid)
        for column, value in enumerate(values)
        if value != bg
    }
    result = []
    while remaining:
        seed = min(remaining)
        color = grid[seed[0]][seed[1]]
        remaining.remove(seed)
        found = {seed}
        queue = deque([seed])
        while queue:
            row, column = queue.popleft()
            for neighbor in (
                (row - 1, column),
                (row + 1, column),
                (row, column - 1),
                (row, column + 1),
            ):
                if neighbor in remaining and (
                    not monochrome or grid[neighbor[0]][neighbor[1]] == color
                ):
                    remaining.remove(neighbor)
                    found.add(neighbor)
                    queue.append(neighbor)
        result.append(frozenset(found))
    return tuple(result)


def bounds(points: frozenset[Point]) -> tuple[int, int, int, int]:
    return (
        min(row for row, _ in points),
        min(column for _, column in points),
        max(row for row, _ in points),
        max(column for _, column in points),
    )


def holes(points: frozenset[Point]) -> set[Point]:
    top, left, bottom, right = bounds(points)
    candidates = {
        (row, column)
        for row in range(top, bottom + 1)
        for column in range(left, right + 1)
        if (row, column) not in points
    }
    boundary = {
        point for point in candidates if point[0] in {top, bottom} or point[1] in {left, right}
    }
    reachable = set(boundary)
    queue = deque(boundary)
    while queue:
        row, column = queue.popleft()
        for neighbor in (
            (row - 1, column),
            (row + 1, column),
            (row, column - 1),
            (row, column + 1),
        ):
            if neighbor in candidates and neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)
    return candidates - reachable


def scene_record(task: str, pairs: list[dict[str, Any]]) -> dict[str, Any]:
    cells = []
    geometry = []
    topology = []
    symmetry = []
    differences = []
    for pair_index, pair in enumerate(pairs):
        source = pair["input"]
        target = pair["output"]
        source_components = components(source)
        same_shape = (len(source), len(source[0])) == (len(target), len(target[0]))
        cells.append(
            {
                "pair": pair_index,
                "input_shape": [len(source), len(source[0])],
                "output_shape": [len(target), len(target[0])],
                "input_color_counts": dict(sorted(Counter(sum(source, [])).items())),
                "output_color_counts": dict(sorted(Counter(sum(target, [])).items())),
            }
        )
        geometry.append(
            {
                "pair": pair_index,
                "component_count": len(source_components),
                "components": [
                    {
                        "bounds": list(bounds(item)),
                        "color": source[next(iter(item))[0]][next(iter(item))[1]],
                        "size": len(item),
                    }
                    for item in source_components
                ],
            }
        )
        topology.append(
            {
                "pair": pair_index,
                "hollow_component_count": sum(bool(holes(item)) for item in source_components),
                "line_like_component_count": sum(
                    bounds(item)[0] == bounds(item)[2] or bounds(item)[1] == bounds(item)[3]
                    for item in source_components
                ),
                "singleton_component_count": sum(len(item) == 1 for item in source_components),
            }
        )
        symmetry.append(
            {
                "pair": pair_index,
                "input_horizontal": source == [list(reversed(row)) for row in source],
                "input_vertical": source == list(reversed(source)),
                "output_horizontal": target == [list(reversed(row)) for row in target],
                "output_vertical": target == list(reversed(target)),
            }
        )
        changed = []
        if same_shape:
            changed = [
                {
                    "column": column,
                    "from": source[row][column],
                    "row": row,
                    "to": target[row][column],
                }
                for row in range(len(source))
                for column in range(len(source[0]))
                if source[row][column] != target[row][column]
            ]
        differences.append(
            {
                "pair": pair_index,
                "same_shape": same_shape,
                "changed_cell_count": len(changed) if same_shape else None,
                "changed_cells": changed,
            }
        )
    return {
        "task": task,
        "representations": {
            "cells_colors": cells,
            "components_geometry": geometry,
            "relations_topology": topology,
            "symmetry": symmetry,
            "input_output_difference": differences,
        },
    }


def task_order_key(task: str, pairs: list[dict[str, Any]]) -> tuple[int, int, int, str]:
    extent_changes = 0
    changed = 0
    for pair in pairs:
        source, target = pair["input"], pair["output"]
        same = (len(source), len(source[0])) == (len(target), len(target[0]))
        extent_changes += int(not same)
        changed += (
            sum(
                left != right
                for source_row, target_row in zip(source, target, strict=True)
                for left, right in zip(source_row, target_row, strict=True)
            )
            if same
            else len(target) * len(target[0])
        )
    return (len(pairs), extent_changes, changed, task)


def mismatch(actual: Grid, expected: Grid) -> dict[str, Any]:
    if (len(actual), len(actual[0])) != (len(expected), len(expected[0])):
        return {
            "shape_mismatch": True,
            "actual_shape": [len(actual), len(actual[0])],
            "expected_shape": [len(expected), len(expected[0])],
            "cell_mismatch_count": None,
            "samples": [],
        }
    rows = [
        {
            "actual": actual[row][column],
            "column": column,
            "expected": expected[row][column],
            "row": row,
        }
        for row in range(len(expected))
        for column in range(len(expected[0]))
        if actual[row][column] != expected[row][column]
    ]
    return {
        "shape_mismatch": False,
        "actual_shape": [len(actual), len(actual[0])],
        "expected_shape": [len(expected), len(expected[0])],
        "cell_mismatch_count": len(rows),
        "samples": rows[:32],
    }


def execute_step(step: dict[str, Any], grid: Grid, token: object) -> Grid:
    family = step.get("family")
    if family == "extraction":
        if set(step) != {"family", "strategy"}:
            raise ValueError("extraction step fields")
        result = ExtractionProgram(step["strategy"]).evaluate(grid)
        return [list(row) for row in result]
    if family not in {"strategy", "grid_transform", "scene_edit", "ray_edit", "conditional"}:
        raise ValueError("unknown governed step family")
    fields = {
        key: value
        for key, value in step.items()
        if key
        in {
            "family",
            "operator",
            "arguments",
            "component_selector",
            "connectivity",
            "anchor_transform",
            "direction_policy",
            "include_source",
            "include_boundary",
            "predicate",
            "depth",
        }
    }
    if set(fields) != set(step):
        raise ValueError("unknown typed step field")
    fields["arguments"] = tuple(fields.get("arguments", ()))
    program = vocabulary.TypedProgram(**fields)
    scene = build_scene(grid, token)
    return vocabulary.execute_typed(program, scene, token)


def execute_program(program: dict[str, Any], grid: Grid, token: object) -> Grid:
    if set(program) != {"steps"} or not isinstance(program["steps"], list):
        raise ValueError("program schema")
    if not 1 <= len(program["steps"]) <= MAX_PROGRAM_DEPTH:
        raise ValueError("program depth")
    serialized = canonical(program).decode("ascii")
    if any(name in serialized for name in (*TASKS, *PROHIBITED_TASKS)):
        raise ValueError("task dispatch prohibited")
    output = [list(row) for row in grid]
    for index, step in enumerate(program["steps"]):
        output = execute_step(step, output, (token, index))
    return output


class AnalysisSession:
    def __init__(self) -> None:
        if TARGET.exists():
            raise RuntimeError("ISSUE_1472_SCIENTIFIC_RUN_ALREADY_CONSUMED")
        TARGET.mkdir(parents=True)
        self.finalized = False
        self.started = time.monotonic()
        self.started_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        verify_index(PREDECESSOR, "evidence-index.json", EXPECTED_1467_INDEX)
        verify_index(
            PREDECESSOR,
            "publication-evidence-index.json",
            EXPECTED_1467_PUBLICATION_INDEX,
        )
        split = load_json(PREDECESSOR / "split-role-authentication.json")
        expected = {row["path"]: row for row in split["task_rows"]}
        if set(TASKS) - set(expected) or set(TASKS) & PROHIBITED_TASKS:
            raise RuntimeError("SPLIT_ROLE_ALLOWLIST")
        inventory = predecessor.inventory_record()
        strategies = [
            row for row in inventory["inventory_rows"] if row["kind"] == "strategy_literal"
        ]
        if inventory["inventory_count"] != 198 or len(strategies) != 92:
            raise RuntimeError("GOVERNED_INVENTORY_IDENTITY")
        self.inventory = inventory
        self.pairs: dict[str, list[dict[str, Any]]] = {}
        custody_rows = []
        for task in TASKS:
            path = source_path(task)
            member = expected[task]
            if path.stat().st_size != member["raw_bytes"]:
                raise RuntimeError(f"SOURCE_SIZE:{task}")
            pairs, prefix = bounded_training_read(path, member)
            self.pairs[task] = pairs
            custody_rows.append(
                {
                    "path": task,
                    "training_pair_count": len(pairs),
                    "training_prefix_bytes_read": len(prefix),
                    "training_prefix_sha256": sha256_bytes(prefix),
                    "test_suffix_bytes_unread": member["raw_bytes"] - len(prefix),
                }
            )
        self.custody = {
            "authority_issue": ISSUE,
            "rows": custody_rows,
            "training_prefix_opens": len(custody_rows),
            "training_prefix_open_ceiling": 11,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "test_suffix_bytes_read": 0,
            "source_task_accesses": 0,
            "protected_accesses": 0,
            "scientific_goal_runs": 1,
            "scientific_goal_retries": 0,
        }
        self.scenes = {task: scene_record(task, pairs) for task, pairs in self.pairs.items()}
        self.order = sorted(TASKS, key=lambda task: task_order_key(task, self.pairs[task]))
        self.candidates: dict[str, list[dict[str, Any]]] = {task: [] for task in TASKS}
        write_json(
            "run-attempt.json",
            {
                "goal_objective": GOAL_OBJECTIVE,
                "scientific_goal_runs": 1,
                "scientific_goal_retries": 0,
                "started_utc": self.started_utc,
                "training_prefix_opens": 11,
            },
        )

    def snapshot(self) -> dict[str, Any]:
        return {
            "task_order": self.order,
            "tasks": [
                {
                    "task": task,
                    "pairs": self.pairs[task],
                    "scene": self.scenes[task],
                }
                for task in self.order
            ],
            "inventory_count": self.inventory["inventory_count"],
            "strategy_literals": sorted(
                row["symbol"]
                for row in self.inventory["inventory_rows"]
                if row["kind"] == "strategy_literal"
            ),
            "unit_verified_concepts": self.inventory["unit_verified_concepts"],
        }

    def evaluate(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.finalized:
            raise RuntimeError("SESSION_FINALIZED")
        task = payload.get("task")
        candidate = payload.get("candidate")
        if task not in self.pairs or not isinstance(candidate, dict):
            raise ValueError("candidate routing")
        if len(self.candidates[task]) >= MAX_CANDIDATES_PER_TASK:
            raise ValueError("candidate ceiling")
        if set(candidate) != {"name", "natural_language", "program", "provenance"}:
            raise ValueError("candidate schema")
        program = candidate["program"]
        identity = sha256_bytes(canonical(program))
        pair_rows = []
        exact = True
        for pair_index, pair in enumerate(self.pairs[task]):
            error = None
            actual = None
            try:
                actual = execute_program(
                    program,
                    pair["input"],
                    (ISSUE, identity, pair_index),
                )
                diagnostic = mismatch(actual, pair["output"])
                pair_exact = (
                    not diagnostic["shape_mismatch"] and not diagnostic["cell_mismatch_count"]
                )
            except (AssertionError, IndexError, KeyError, TypeError, ValueError) as exc:
                diagnostic = None
                pair_exact = False
                error = {"type": type(exc).__name__, "message": str(exc)}
            exact = exact and pair_exact
            pair_rows.append(
                {
                    "actual": actual,
                    "diagnostic": diagnostic,
                    "error": error,
                    "exact": pair_exact,
                    "pair": pair_index,
                }
            )
        record = {
            **candidate,
            "description_length": len(canonical(program)),
            "exact": exact,
            "identity": identity,
            "pair_results": pair_rows,
            "program_depth": len(program["steps"]),
            "task": task,
            "vocabulary_status": "EXISTING",
        }
        self.candidates[task].append(record)
        return record

    def finalize(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.finalized:
            raise RuntimeError("SESSION_FINALIZED")
        required = {
            "authority",
            "goal_provenance",
            "task_analyses",
            "revisit_ledger",
            "reusable_subprogram_matrix",
            "vocabulary_overlap_audit",
            "proposals",
        }
        if set(payload) != required:
            raise ValueError("finalization schema")
        authority = authenticate_authority(payload["authority"])
        analyses = payload["task_analyses"]
        if (
            not isinstance(analyses, list)
            or len(analyses) != 11
            or {row.get("task") for row in analyses} != set(TASKS)
        ):
            raise ValueError("task analysis population")
        disposition_rows = []
        exact_programs = []
        facts = []
        hypotheses = []
        for row in analyses:
            task = row["task"]
            disposition = row.get("disposition")
            if disposition not in ALLOWED_DISPOSITIONS:
                raise ValueError(f"disposition:{task}")
            task_candidates = self.candidates[task]
            exact = [candidate for candidate in task_candidates if candidate["exact"]]
            claimed = row.get("claimed_program_identities", [])
            if any(
                identity not in {candidate["identity"] for candidate in exact}
                for identity in claimed
            ):
                raise ValueError(f"unproved claim:{task}")
            if disposition.startswith("TRAINING_EXACT") and not claimed:
                raise ValueError(f"exact disposition without claim:{task}")
            if len(task_candidates) > MAX_CANDIDATES_PER_TASK:
                raise ValueError(f"candidate budget:{task}")
            facts.append({"task": task, "observed_facts": row["observed_facts"]})
            hypotheses.append(
                {
                    "task": task,
                    "natural_language_transformation": row["natural_language_transformation"],
                    "hypotheses": row["hypotheses"],
                }
            )
            disposition_rows.append(
                {
                    "task": task,
                    "disposition": disposition,
                    "candidate_count": len(task_candidates),
                    "exact_program_count": len(exact),
                    "claimed_program_identities": claimed,
                    "first_pass_stop": row["first_pass_stop"],
                    "non_improving_rounds": row["non_improving_rounds"],
                    "revisited": row["revisited"],
                }
            )
            exact_programs.extend(
                {
                    "task": task,
                    "identity": candidate["identity"],
                    "name": candidate["name"],
                    "natural_language": candidate["natural_language"],
                    "program": candidate["program"],
                    "description_length": candidate["description_length"],
                    "all_training_pairs_exact": True,
                }
                for candidate in exact
                if candidate["identity"] in claimed
            )
        proposals = payload["proposals"]
        if not isinstance(proposals, list) or len(proposals) > MAX_PROPOSALS:
            raise ValueError("proposal ceiling")
        required_proposal = {
            "namespaced_id",
            "definition",
            "typed_inputs",
            "typed_output",
            "preconditions",
            "non_goals",
            "failure_behavior",
            "relation_to_existing_primitives",
            "positive_examples",
            "counterexamples",
            "complexity_cost",
            "candidate_corpus_tasks",
            "recommendation",
            "lifecycle",
            "supporting_tasks",
            "support_class",
        }
        for proposal in proposals:
            if set(proposal) != required_proposal or proposal["lifecycle"] != "PROPOSED":
                raise ValueError("proposal schema/lifecycle")
            if len(proposal["positive_examples"]) < 3 or len(proposal["counterexamples"]) < 2:
                raise ValueError("proposal examples")
            support = proposal["supporting_tasks"]
            if proposal["support_class"] == "CROSS_TASK" and len(set(support)) < 2:
                raise ValueError("cross-task support")
            if proposal["support_class"] == "SINGLE_TASK_HYPOTHESIS" and len(set(support)) != 1:
                raise ValueError("single-task support")
        write_json("authority-authentication.json", authority)
        write_json(
            "predecessor-authentication.json",
            {
                "issue_1467_evidence_index_sha256": EXPECTED_1467_INDEX,
                "issue_1467_publication_index_sha256": EXPECTED_1467_PUBLICATION_INDEX,
                "issue_1467_terminal_state": load_json(PREDECESSOR / "terminal-summary.json")[
                    "completion_state"
                ],
                "issue_1467_preservation": load_json(PREDECESSOR / "preservation-record.json")[
                    "result"
                ],
            },
        )
        write_json("split-role-authentication.json", {"allowlist": list(TASKS), "count": 11})
        write_json("inventory-record.json", self.inventory)
        write_json("goal-provenance.json", payload["goal_provenance"])
        write_json("training-custody.json", self.custody)
        write_json("task-order.json", {"easy_first_order": self.order})
        write_json("scene-representations.json", {"rows": list(self.scenes.values())})
        write_json("facts.json", {"rows": facts, "facts_separate_from_hypotheses": True})
        write_json(
            "hypotheses.json",
            {"rows": hypotheses, "hypotheses_separate_from_facts": True},
        )
        write_json(
            "candidate-programs.json",
            {"rows": [candidate for task in self.order for candidate in self.candidates[task]]},
        )
        write_json("exact-programs.json", {"rows": exact_programs})
        write_json("task-dispositions.json", {"rows": disposition_rows})
        write_json("revisit-ledger.json", payload["revisit_ledger"])
        write_json("reusable-subprogram-matrix.json", payload["reusable_subprogram_matrix"])
        write_json("vocabulary-overlap-audit.json", payload["vocabulary_overlap_audit"])
        write_json("proposal-dossiers.json", {"rows": proposals})
        write_json(
            "zero-effects.json",
            {
                "external_hosted_model_calls": 0,
                "claude_calls": 0,
                "paid_model_calls": 0,
                "model_generated_code_executions": 0,
                "primitive_implementations": 0,
                "primitive_admissions": 0,
                "official_corpus_insertions": 0,
                "solver_integrations": 0,
                "runtime_emissions": 0,
                "public_api_changes": 0,
                "persistent_format_changes": 0,
                "split_changes": 0,
                "paper_claims": 0,
            },
        )
        disposition_counts = Counter(row["disposition"] for row in disposition_rows)
        terminal = {
            "terminal_token": "COMPLETE_WITH_FINDINGS",
            "completion_state": "COMPLETE_WITH_FINDINGS",
            "tasks_authorized": 11,
            "task_rows": 11,
            "missing_tasks": 0,
            "duplicate_tasks": 0,
            "silent_tasks": 0,
            "nonterminal_tasks": 0,
            "disposition_counts": dict(sorted(disposition_counts.items())),
            "exact_programs": len(exact_programs),
            "proposals": len(proposals),
            "training_prefix_opens": 11,
            "scientific_goal_runs": 1,
            "scientific_goal_retries": 0,
            "cross_task_consolidation_passes": 1,
            "external_model_calls": 0,
            "test_input_accesses": 0,
            "test_output_accesses": 0,
            "protected_accesses": 0,
            "source_task_accesses": 0,
            "elapsed_seconds": round(time.monotonic() - self.started, 6),
        }
        write_json("terminal-summary.json", terminal)
        write_json("evidence-index.json", evidence_index({"evidence-index.json"}))
        self.finalized = True
        return terminal


def evidence_index(excluded: set[str]) -> dict[str, Any]:
    return {
        "rows": [
            {
                "bytes": path.stat().st_size,
                "path": path.name,
                "sha256": digest(path),
            }
            for path in sorted(TARGET.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.name not in excluded
        ],
        "self_excluding": True,
        "verification_errors": 0,
    }


def serve() -> None:
    token = os.environ.get("ISSUE_1472_SESSION_TOKEN")
    if not token:
        raise RuntimeError("SESSION_TOKEN_REQUIRED")
    port = int(os.environ.get("ISSUE_1472_SESSION_PORT", "14720"))
    session = AnalysisSession()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def respond(self, status: int, value: object) -> None:
            payload = canonical(value)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def authorized(self) -> bool:
            return self.headers.get("X-Issue-1472-Token") == token

        def do_GET(self) -> None:
            if not self.authorized() or self.path != "/snapshot":
                self.respond(403, {"error": "forbidden"})
                return
            self.respond(200, session.snapshot())

        def do_POST(self) -> None:
            if not self.authorized():
                self.respond(403, {"error": "forbidden"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length))
                if self.path == "/evaluate":
                    result = session.evaluate(payload)
                elif self.path == "/finalize":
                    result = session.finalize(payload)
                else:
                    self.respond(404, {"error": "not found"})
                    return
            except (KeyError, RuntimeError, TypeError, ValueError) as exc:
                self.respond(400, {"error": type(exc).__name__, "message": str(exc)})
                return
            self.respond(200, result)

    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
