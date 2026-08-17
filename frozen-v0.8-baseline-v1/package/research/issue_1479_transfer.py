"""One-run governed independent-transfer sprint for Issue #1479 OPTION_1."""

from __future__ import annotations

from collections import Counter, deque
import json
from pathlib import Path
import time
from typing import Any, Callable

from arc_skill_engine._internal.component_fill_state_inversion_v0 import (
    ComponentPartition as FillPartition,
)
from arc_skill_engine._internal.component_fill_state_inversion_v0 import (
    ComponentSelector as FillSelector,
)
from arc_skill_engine._internal.component_fill_state_inversion_v0 import (
    component_fill_state_inversion,
)
from arc_skill_engine._internal.development_vocabulary_v1 import (
    DevelopmentIdentityAuthority,
)
from arc_skill_engine._internal.development_vocabulary_v4 import Connectivity
from arc_skill_engine._internal.occupancy_stopped_anchor_ray_v0 import (
    AnchorRaySpec,
    AnchorSelector,
    RayDirection,
    RayPaintColorPolicy,
    occupancy_stopped_anchor_ray,
)
from arc_skill_engine._internal.segment_to_orthogonal_target_v0 import (
    ComponentPartition as SegmentPartition,
)
from arc_skill_engine._internal.segment_to_orthogonal_target_v0 import (
    ComponentSelector as SegmentSelector,
)
from arc_skill_engine._internal.segment_to_orthogonal_target_v0 import (
    SegmentPaintColorPolicy,
    TargetSelector,
    segment_to_orthogonal_target,
)
from research import issue_1477_occupancy_adjudication as occupancy_source
from research import issue_1477_segment_to_target as segment_source
from research.issue_1477_common import (
    Grid,
    Point,
    background_token,
    canonical,
    evidence_index,
    exact_color,
    exact_grid,
    governed_head,
    integer_tokens,
    mask,
    sha256_bytes,
    subject,
    write_json,
)
from research.issue_1479_precommit import (
    GOVERNED_MAIN,
    SELECTION,
    SELECTION_COMMENT_ID,
    STRATEGIES,
)


ISSUE = 1479
ENGINE = Path(__file__).resolve().parents[1]
APPROVED_DEVELOPMENT = Path(
    r"C:\tmp\arc-skill-engine-issue-1431-conceptarc-development-v1\development"
)
MATERIALIZATION_RECORD = APPROVED_DEVELOPMENT.parent / "materialization-record.json"
MATERIALIZATION_RECORD_SHA256 = (
    "1ebdc54e91f325e305bf1233a696e19597d7cfedadc1973b4aa993624ed79ad4"
)
PRECOMMIT = ENGINE / "research/artifacts/issue-1479-transfer-precommit-v1"
PRECOMMIT_INDEX_SHA256 = (
    "4defdca728edde5fc68ad152b3b5c805cb487a11519d4f38d9c83f9271fa9a99"
)
PRIOR_CUSTODY = (
    ENGINE / "research/artifacts/issue-1450-conceptarc-high-leverage-vocabulary-v1"
)
PRIOR_CUSTODY_INDEX_SHA256 = (
    "8a440a30c16029d0354309b474df20216179e4d932fb4160f573ee60ade57c8e"
)
PRIOR_CUSTODY_SHA256 = (
    "466b22dcf948b3d22d36638795dd5bafee9678097f07a713f15de78a350874bf"
)
TARGET = ENGINE / "research/artifacts/issue-1479-independent-transfer-v1"
CANDIDATE_CEILING = 2048
_FOUR = ((-1, 0), (1, 0), (0, -1), (0, 1))
_EIGHT = _FOUR + ((-1, -1), (-1, 1), (1, -1), (1, 1))


class Authority(DevelopmentIdentityAuthority):
    def __init__(self, lane: str, task: str, pair: int, candidate: int) -> None:
        self.lane = lane
        self.task = task
        self.pair = pair
        self.candidate = candidate
        self.counter = 0

    def allocate_subject(self, *, purpose: str):  # type: ignore[no-untyped-def]
        self.counter += 1
        return subject(
            (
                ISSUE,
                self.lane,
                self.task,
                self.pair,
                self.candidate,
                purpose,
                self.counter,
            )
        )


def safe_mismatch(expected: Grid, actual: Grid) -> dict[str, Any]:
    expected_shape = [len(expected), len(expected[0]) if expected else 0]
    actual_shape = [len(actual), len(actual[0]) if actual else 0]
    samples = []
    overlap_rows = min(expected_shape[0], actual_shape[0])
    overlap_columns = min(expected_shape[1], actual_shape[1])
    count = (
        expected_shape[0] * expected_shape[1]
        + actual_shape[0] * actual_shape[1]
        - 2 * overlap_rows * overlap_columns
    )
    for row in range(overlap_rows):
        for column in range(overlap_columns):
            if expected[row][column] != actual[row][column]:
                count += 1
                if len(samples) < 32:
                    samples.append(
                        {
                            "actual": actual[row][column],
                            "column": column,
                            "expected": expected[row][column],
                            "row": row,
                        }
                    )
    return {
        "actual_shape": actual_shape,
        "cell_mismatch_count": count,
        "expected_shape": expected_shape,
        "samples": samples,
    }


def verify_precommit() -> dict[str, Any]:
    index_path = PRECOMMIT / "evidence-index.json"
    raw_index = index_path.read_bytes()
    if sha256_bytes(raw_index) != PRECOMMIT_INDEX_SHA256:
        raise RuntimeError("ISSUE_1479_PRECOMMIT_INDEX_IDENTITY")
    index = json.loads(raw_index)
    for row in index["rows"]:
        value = (PRECOMMIT / row["path"]).read_bytes()
        if len(value) != row["bytes"] or sha256_bytes(value) != row["sha256"]:
            raise RuntimeError("ISSUE_1479_PRECOMMIT_MEMBER_IDENTITY")
    record = json.loads((PRECOMMIT / "transfer-precommit.json").read_bytes())
    if record["corpus_member_opens"] or record["training_prefix_opens"]:
        raise RuntimeError("ISSUE_1479_PRECOMMIT_WAS_NOT_METADATA_ONLY")
    return record


def verify_development_materialization() -> None:
    """Authenticate the external development-only materialization before science."""

    materialization = MATERIALIZATION_RECORD.read_bytes()
    if sha256_bytes(materialization) != MATERIALIZATION_RECORD_SHA256:
        raise RuntimeError("ISSUE_1479_DEVELOPMENT_MATERIALIZATION_IDENTITY")
    materialization_record = json.loads(materialization)
    if (
        materialization_record["concept_commit"]
        != "0e67da6af879e4bad3d7cd3c196e8d551b445725"
        or materialization_record["development_materialized"] != 128
        or materialization_record["protected_materialized"] != 0
        or materialization_record["split_sha256"]
        != "6a39ccc6d92b8bafbc457bacd9c2ad2a2e1aa147730ae84d1f94ce4729e7ef6f"
    ):
        raise RuntimeError("ISSUE_1479_DEVELOPMENT_MATERIALIZATION_SCOPE")


def verified_prefix_identities() -> dict[str, dict[str, Any]]:
    """Load prefix identities sealed before Issue #1479 in governed evidence."""

    raw_index = (PRIOR_CUSTODY / "evidence-index.json").read_bytes()
    if sha256_bytes(raw_index) != PRIOR_CUSTODY_INDEX_SHA256:
        raise RuntimeError("ISSUE_1479_PRIOR_CUSTODY_INDEX_IDENTITY")
    index = json.loads(raw_index)
    row = next(
        (item for item in index["rows"] if item["path"] == "training-custody.json"),
        None,
    )
    raw_custody = (PRIOR_CUSTODY / "training-custody.json").read_bytes()
    if (
        row is None
        or row["bytes"] != len(raw_custody)
        or row["sha256"] != PRIOR_CUSTODY_SHA256
        or sha256_bytes(raw_custody) != PRIOR_CUSTODY_SHA256
    ):
        raise RuntimeError("ISSUE_1479_PRIOR_CUSTODY_MEMBER_IDENTITY")
    result = {}
    for item in json.loads(raw_custody)["rows"]:
        prefix_bytes = item.get("training_prefix_bytes_read")
        prefix_sha256 = item.get("training_prefix_sha256")
        if (
            type(item.get("path")) is not str
            or type(prefix_bytes) is not int
            or prefix_bytes <= 0
            or type(prefix_sha256) is not str
            or len(prefix_sha256) != 64
        ):
            raise RuntimeError("ISSUE_1479_PRIOR_PREFIX_IDENTITY_INVALID")
        result[item["path"]] = {
            "training_prefix_bytes_read": prefix_bytes,
            "training_prefix_sha256": prefix_sha256,
        }
    return result


def _authorized_path(relative: str, member: dict[str, Any]) -> Path:
    if relative != member["path"]:
        raise RuntimeError("ISSUE_1479_PATH_NOT_PRECOMMITTED")
    parts = Path(relative).parts
    if len(parts) != 3 or parts[0] != "corpus":
        raise RuntimeError("ISSUE_1479_PATH_NOT_ONE_CONCEPTARC_MEMBER")
    resolved = (APPROVED_DEVELOPMENT / parts[1] / parts[2]).resolve()
    approved = APPROVED_DEVELOPMENT.resolve()
    if resolved.parent == approved or approved not in resolved.parents:
        raise RuntimeError("ISSUE_1479_PATH_ESCAPES_APPROVED_DEVELOPMENT")
    return resolved


def bounded_training_read(
    relative: str, member: dict[str, Any]
) -> tuple[list[dict[str, Grid]], bytes]:
    """Read exactly the top-level train array and stop before the suffix comma."""

    path = _authorized_path(relative, member)
    marker = b'{"train":'
    prefix = bytearray()
    with path.open("rb") as handle:
        head = handle.read(len(marker))
        prefix.extend(head)
        if head != marker:
            raise RuntimeError("ISSUE_1479_UNEXPECTED_CORPUS_ENCODING")
        depth = 0
        in_string = False
        escaped = False
        while len(prefix) < member["bytes"]:
            byte = handle.read(1)
            if not byte:
                raise RuntimeError("ISSUE_1479_TRAIN_ARRAY_UNTERMINATED")
            prefix.extend(byte)
            value = byte[0]
            if in_string:
                if escaped:
                    escaped = False
                elif value == 0x5C:
                    escaped = True
                elif value == 0x22:
                    in_string = False
                continue
            if value == 0x22:
                in_string = True
            elif value == 0x5B:
                depth += 1
            elif value == 0x5D:
                depth -= 1
                if depth == 0:
                    break
            elif depth == 0 and value not in b" \t\r\n":
                raise RuntimeError("ISSUE_1479_TRAIN_ARRAY_EXPECTED")
    if depth != 0 or in_string:
        raise RuntimeError("ISSUE_1479_TRAIN_PREFIX_INVALID")
    if (
        len(prefix) != member.get("training_prefix_bytes_read")
        or sha256_bytes(bytes(prefix)) != member.get("training_prefix_sha256")
    ):
        raise RuntimeError("ISSUE_1479_TRAIN_PREFIX_IDENTITY_MISMATCH")
    pairs = json.loads(bytes(prefix[len(marker) :]))
    if (
        type(pairs) is not list
        or not pairs
        or any(type(pair) is not dict or set(pair) != {"input", "output"} for pair in pairs)
    ):
        raise RuntimeError("ISSUE_1479_TRAIN_PAIRS_INVALID")
    return pairs, bytes(prefix)


def raw_components(
    rows: Grid, background: int, connectivity: Connectivity
) -> tuple[tuple[frozenset[Point], int], ...]:
    offsets = _FOUR if connectivity is Connectivity.FOUR else _EIGHT
    remaining = {
        (row, column)
        for row, values in enumerate(rows)
        for column, value in enumerate(values)
        if value != background
    }
    result = []
    while remaining:
        start = min(remaining)
        color = rows[start[0]][start[1]]
        points = {start}
        remaining.remove(start)
        queue = deque([start])
        while queue:
            row, column = queue.popleft()
            for delta_row, delta_column in offsets:
                neighbor = row + delta_row, column + delta_column
                if neighbor in remaining and rows[neighbor[0]][neighbor[1]] == color:
                    remaining.remove(neighbor)
                    points.add(neighbor)
                    queue.append(neighbor)
        result.append((frozenset(points), color))
    return tuple(result)


def component_candidates() -> list[dict[str, Any]]:
    return [
        {
            "component_connectivity": component.name,
            "partition": "ALL_MAXIMAL_MONOCHROME_FOREGROUND_COMPONENTS",
            "reachability_connectivity": reachability.name,
            "selector": "ALL_PARTITION_COMPONENTS",
        }
        for component in Connectivity
        for reachability in Connectivity
    ]


def segment_candidates() -> list[dict[str, Any]]:
    return [
        {
            "paint_color_policy": SegmentPaintColorPolicy.SOURCE_COMPONENT_COLOR.name,
            "partition": "ALL_MAXIMAL_FOUR_CONNECTED_MONOCHROME_FOREGROUND_COMPONENTS",
            "source_selector": "ALL_NON_TARGET_COMPONENTS",
            "target_selector": "UNIQUE_ORTHOGONAL_RELATIONAL_TARGET",
        }
    ]


def occupancy_candidates() -> list[dict[str, Any]]:
    selectors = (
        "unique_singleton_component",
        "all_singletons_of_unique_least_frequent_nonbackground_color",
    )
    directions = tuple(RayDirection)
    result = []
    for connectivity in Connectivity:
        for selector in selectors:
            for bits in range(1, 1 << len(directions)):
                chosen = [
                    direction.name
                    for index, direction in enumerate(directions)
                    if bits & (1 << index)
                ]
                result.append(
                    {
                        "anchor_connectivity": connectivity.name,
                        "anchor_selector": selector,
                        "directions": chosen,
                        "launch": "SINGLETON_COMPONENT_CELL",
                        "paint_color_policy": RayPaintColorPolicy.ANCHOR_COMPONENT_COLOR.name,
                    }
                )
    return result


def execute_component(
    rows: Grid, task: str, pair: int, candidate_index: int, program: dict[str, Any]
) -> Grid:
    background = background_token(rows)
    component_connectivity = Connectivity[program["component_connectivity"]]
    reachability_connectivity = Connectivity[program["reachability_connectivity"]]
    components = raw_components(rows, background, component_connectivity)
    source = exact_grid(rows, "component-transfer", task, pair)
    masks = tuple(
        mask(source, points, (task, pair, candidate_index, index))
        for index, (points, _) in enumerate(components)
    )
    result = component_fill_state_inversion(
        source,
        FillPartition(masks),
        FillSelector(masks),
        component_connectivity,
        reachability_connectivity,
        exact_color(source, background),
        Authority("component-transfer", task, pair, candidate_index),
    )
    return integer_tokens(result)


def execute_segment(
    rows: Grid, task: str, pair: int, candidate_index: int, program: dict[str, Any]
) -> Grid:
    del program
    background = background_token(rows)
    components = raw_components(rows, background, Connectivity.FOUR)
    target_index, source_indices = segment_source.relational_roles(components)
    source = exact_grid(rows, "segment-transfer", task, pair)
    masks = tuple(
        mask(source, points, (task, pair, candidate_index, index))
        for index, (points, _) in enumerate(components)
    )
    result = segment_to_orthogonal_target(
        source,
        SegmentPartition(masks),
        SegmentSelector(tuple(masks[index] for index in source_indices)),
        TargetSelector(masks[target_index]),
        exact_color(source, background),
        SegmentPaintColorPolicy.SOURCE_COMPONENT_COLOR,
        Authority("segment-transfer", task, pair, candidate_index),
    )
    return integer_tokens(result)


def execute_occupancy(
    rows: Grid, task: str, pair: int, candidate_index: int, program: dict[str, Any]
) -> Grid:
    background = background_token(rows)
    connectivity = Connectivity[program["anchor_connectivity"]]
    components = raw_components(rows, background, connectivity)
    anchors = occupancy_source.select_anchors(rows, components, program["anchor_selector"])
    directions = tuple(RayDirection[name] for name in program["directions"])
    source = exact_grid(rows, "occupancy-transfer", task, pair)
    selector = AnchorSelector(
        tuple(
            AnchorRaySpec(
                mask(source, points, (task, pair, candidate_index, index)),
                min(points),
                directions,
            )
            for index, (points, _) in enumerate(anchors)
        )
    )
    result = occupancy_stopped_anchor_ray(
        source,
        selector,
        connectivity,
        exact_color(source, background),
        RayPaintColorPolicy.ANCHOR_COMPONENT_COLOR,
        Authority("occupancy-transfer", task, pair, candidate_index),
    )
    return integer_tokens(result)


Executor = Callable[[Grid, str, int, int, dict[str, Any]], Grid]


def evaluate_task(
    task: str,
    pairs: list[dict[str, Grid]],
    programs: list[dict[str, Any]],
    executor: Executor,
) -> dict[str, Any]:
    if not programs or len(programs) > CANDIDATE_CEILING:
        raise RuntimeError("ISSUE_1479_CANDIDATE_BUDGET")
    candidate_rows = []
    exact_programs = []
    for candidate_index, program in enumerate(programs):
        pair_rows = []
        all_exact = True
        for pair_index, pair in enumerate(pairs):
            try:
                actual = executor(
                    pair["input"], task, pair_index, candidate_index, program
                )
                error = None
                exact = actual == pair["output"]
            except Exception as exc:
                actual = None
                exact = False
                error = {"message": str(exc), "type": type(exc).__name__}
            all_exact = all_exact and exact
            pair_rows.append(
                {
                    "actual_sha256": (
                        sha256_bytes(canonical(actual)) if actual is not None else None
                    ),
                    "error": error,
                    "exact": exact,
                    "expected_sha256": sha256_bytes(canonical(pair["output"])),
                    "input_sha256": sha256_bytes(canonical(pair["input"])),
                    "mismatch": (
                        safe_mismatch(pair["output"], actual)
                        if actual is not None and not exact
                        else None
                    ),
                    "pair": pair_index,
                }
            )
        if all_exact:
            exact_programs.append(candidate_index)
        candidate_rows.append(
            {
                "all_visible_pairs_exact": all_exact,
                "candidate_index": candidate_index,
                "pair_results": pair_rows,
                "program": program,
            }
        )
    return {
        "candidate_count": len(programs),
        "candidate_ceiling": CANDIDATE_CEILING,
        "candidates": candidate_rows,
        "disposition": (
            "INDEPENDENT_TRAINING_EXACT_SUPPORT"
            if exact_programs
            else "NO_EXACT_ADAPTER_WITHIN_GOVERNED_SURFACE"
        ),
        "exact_program_indices": exact_programs,
        "training_pair_count": len(pairs),
    }


def run_lane(
    strategy: str,
    allowlist: list[dict[str, Any]],
    prefix_identities: dict[str, dict[str, Any]],
    programs: list[dict[str, Any]],
    executor: Executor,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    custody = []
    tasks = []
    for member in allowlist:
        try:
            identity = prefix_identities.get(member["path"])
            if identity is None:
                raise RuntimeError("ISSUE_1479_PREFIX_IDENTITY_NOT_PRESEALED")
            authenticated_member = {**member, **identity}
            pairs, prefix = bounded_training_read(member["path"], authenticated_member)
            result = evaluate_task(member["task_id"], pairs, programs, executor)
            error = None
        except Exception as exc:
            pairs = []
            prefix = b""
            error = {"message": str(exc), "type": type(exc).__name__}
            result = {
                "candidate_ceiling": CANDIDATE_CEILING,
                "candidate_count": 0,
                "candidates": [],
                "disposition": "EXECUTION_FAILURE_WITH_EVIDENCE",
                "exact_program_indices": [],
                "training_pair_count": 0,
            }
        custody.append(
            {
                "corpus_raw_bytes_from_precommit_metadata": member["bytes"],
                "corpus_raw_sha256_from_precommit_metadata": member["raw_sha256"],
                "error": error,
                "path": member["path"],
                "prefix_authenticated_before_evaluation": error is None,
                "prior_custody_index_sha256": PRIOR_CUSTODY_INDEX_SHA256,
                "test_suffix_bytes_unread": member["bytes"] - len(prefix),
                "training_pair_count": len(pairs),
                "training_prefix_bytes_read": len(prefix),
                "training_prefix_sha256": sha256_bytes(prefix) if prefix else None,
            }
        )
        tasks.append({"path": member["path"], "task_id": member["task_id"], **result})
    return {
        "strategy": strategy,
        "scientific_runs": 1,
        "scientific_retries": 0,
        "task_count": len(tasks),
        "tasks": tasks,
    }, custody


def _expect_error(
    strategy: str, case: str, guard: str, operation: Callable[[], object]
) -> dict[str, Any]:
    try:
        operation()
    except Exception as exc:
        observed = str(exc)
        passed = guard in observed
        return {
            "case": case,
            "expected_guard": guard,
            "observed_error": {"message": observed, "type": type(exc).__name__},
            "outcome": "FAIL_CLOSED" if passed else "WRONG_FAILURE",
            "passed": passed,
            "strategy": strategy,
        }
    return {
        "case": case,
        "expected_guard": guard,
        "observed_error": None,
        "outcome": "UNEXPECTED_SUCCESS",
        "passed": False,
        "strategy": strategy,
    }


def _segment_blocker_case() -> Grid:
    rows = [
        [3, 3, 3, 3, 3],
        [0, 0, 0, 0, 0],
        [0, 0, 4, 0, 0],
        [0, 0, 0, 0, 0],
        [0, 0, 2, 0, 0],
    ]
    source = exact_grid(rows, "adversarial", "segment-blocker", 0)
    target = frozenset((0, column) for column in range(5))
    blocker = frozenset({(2, 2)})
    segment = frozenset({(4, 2)})
    masks = tuple(
        mask(source, points, ("adversarial-segment", index))
        for index, points in enumerate((target, blocker, segment))
    )
    return integer_tokens(
        segment_to_orthogonal_target(
            source,
            SegmentPartition(masks),
            SegmentSelector((masks[2],)),
            TargetSelector(masks[0]),
            exact_color(source, 0),
            SegmentPaintColorPolicy.SOURCE_COMPONENT_COLOR,
            Authority("adversarial", "segment-blocker", 0, 0),
        )
    )


def _governed_occupancy_surface(
    rows: Grid,
    specifications: tuple[
        tuple[frozenset[Point], Point, tuple[RayDirection, ...]], ...
    ],
) -> Grid:
    source = exact_grid(rows, "adversarial", "occupancy", 0)
    selector = AnchorSelector(
        tuple(
            AnchorRaySpec(
                mask(source, points, ("adversarial-occupancy", index)),
                launch,
                directions,
            )
            for index, (points, launch, directions) in enumerate(specifications)
        )
    )
    return integer_tokens(
        occupancy_stopped_anchor_ray(
            source,
            selector,
            Connectivity.FOUR,
            exact_color(source, 0),
            RayPaintColorPolicy.ANCHOR_COMPONENT_COLOR,
            Authority("adversarial", "occupancy", 0, 0),
        )
    )


def _barrier_case() -> bool:
    rows = [
        [0, 3, 3, 3, 0],
        [0, 3, 0, 3, 0],
        [0, 3, 2, 3, 0],
        [0, 3, 0, 3, 0],
        [0, 3, 3, 3, 0],
    ]
    actual = _governed_occupancy_surface(
        rows,
        ((frozenset({(2, 2)}), (2, 2), (RayDirection.UP, RayDirection.DOWN)),),
    )
    return (
        actual[1][2] == actual[3][2] == 2
        and actual[0][2] == actual[4][2] == 3
        and actual[2][2] == 2
    )


def adversarial_matrix() -> dict[str, Any]:
    """Execute a deterministic fail-closed matrix without corpus access."""

    four_program = component_candidates()[0]
    rows = [
        _expect_error(
            STRATEGIES[0],
            "STATE_UNDEFINED singleton",
            "STATE_UNDEFINED",
            lambda: execute_component([[0, 0], [0, 1]], "synthetic", 0, 0, four_program),
        ),
        _expect_error(
            STRATEGIES[0],
            "touching selected components",
            "selected components cannot touch",
            lambda: execute_component(
                [[0, 0, 0], [0, 1, 2], [0, 0, 0]],
                "synthetic",
                0,
                0,
                four_program,
            ),
        ),
        _expect_error(
            STRATEGIES[1],
            "ambiguous relational target",
            "relational target role must be unique",
            lambda: segment_source.relational_roles(
                (
                    (frozenset({(1, 0), (1, 1)}), 2),
                    (frozenset({(4, 4), (4, 5)}), 3),
                )
            ),
        ),
        _expect_error(
            STRATEGIES[1],
            "original occupied blocker",
            "extension path contains an originally occupied blocker",
            _segment_blocker_case,
        ),
        _expect_error(
            STRATEGIES[2],
            "zero-length ray",
            "zero-length ray is not permitted",
            lambda: _governed_occupancy_surface(
                [[1, 2, 0]],
                ((frozenset({(0, 0)}), (0, 0), (RayDirection.RIGHT,)),),
            ),
        ),
        _expect_error(
            STRATEGIES[2],
            "conflicting independent rays",
            "independently planned ray paths conflict",
            lambda: _governed_occupancy_surface(
                [
                    [0, 0, 2, 0, 0],
                    [0, 0, 0, 0, 0],
                    [1, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                ],
                (
                    (
                        frozenset({(2, 0)}),
                        (2, 0),
                        (RayDirection.RIGHT, RayDirection.DOWN),
                    ),
                    (
                        frozenset({(0, 2)}),
                        (0, 2),
                        (RayDirection.RIGHT, RayDirection.DOWN),
                    ),
                ),
            ),
        ),
    ]
    barrier_passed = _barrier_case()
    rows.append(
        {
            "case": "pre-existing barrier",
            "expected_guard": "immutable original occupancy snapshot",
            "observed_error": None,
            "outcome": "PRESERVED_AND_STOPPED" if barrier_passed else "BARRIER_MUTATED",
            "passed": barrier_passed,
            "strategy": STRATEGIES[2],
        }
    )
    return {
        "adversarial_harness_commit": governed_head(ENGINE),
        "corpus_accesses": 0,
        "matrix_rows": rows,
        "passed": all(row["passed"] for row in rows),
    }


def solver_readiness(lanes: list[dict[str, Any]]) -> dict[str, Any]:
    summaries = []
    for lane in lanes:
        exact = [
            task for task in lane["tasks"] if task["disposition"] == "INDEPENDENT_TRAINING_EXACT_SUPPORT"
        ]
        ambiguous = [task for task in exact if len(task["exact_program_indices"]) > 1]
        summaries.append(
            {
                "strategy": lane["strategy"],
                "exact_support_tasks": len(exact),
                "ambiguous_exact_support_tasks": len(ambiguous),
                "no_exact_tasks": sum(
                    task["disposition"] == "NO_EXACT_ADAPTER_WITHIN_GOVERNED_SURFACE"
                    for task in lane["tasks"]
                ),
                "execution_failure_tasks": sum(
                    task["disposition"] == "EXECUTION_FAILURE_WITH_EVIDENCE"
                    for task in lane["tasks"]
                ),
            }
        )
    return {
        "disposition": "NON_EMITTING_EVIDENCE_ONLY_NOT_SOLVER_INTEGRATED",
        "emits_answers": False,
        "integration_authorized": False,
        "lifecycle_changes": 0,
        "runtime_registration_changes": 0,
        "strategy_summaries": summaries,
    }


def run_once() -> dict[str, Any]:
    if TARGET.exists():
        raise RuntimeError("ISSUE_1479_SCIENTIFIC_RUN_ALREADY_CONSUMED")
    precommit = verify_precommit()
    verify_development_materialization()
    prefix_identities = verified_prefix_identities()
    started = time.monotonic()
    TARGET.mkdir(parents=True)
    write_json(
        TARGET,
        "run-attempt.json",
        {
            "issue": ISSUE,
            "governed_main": GOVERNED_MAIN,
            "precommit_commit": "b8b1a42e6a4034529169b384b1919b09088bb45d",
            "precommit_index_sha256": PRECOMMIT_INDEX_SHA256,
            "approved_development_materialization_sha256": MATERIALIZATION_RECORD_SHA256,
            "scientific_harness_commit": governed_head(ENGINE),
            "selection": SELECTION,
            "selection_comment_id": SELECTION_COMMENT_ID,
            "scientific_runs_by_strategy": {strategy: 1 for strategy in STRATEGIES},
            "scientific_retries_by_strategy": {strategy: 0 for strategy in STRATEGIES},
        },
    )
    definitions: tuple[tuple[list[dict[str, Any]], Executor], ...] = (
        (component_candidates(), execute_component),
        (segment_candidates(), execute_segment),
        (occupancy_candidates(), execute_occupancy),
    )
    lanes = []
    all_custody = []
    for strategy, (programs, executor) in zip(STRATEGIES, definitions, strict=True):
        lane, custody = run_lane(
            strategy,
            precommit["allowlists"][strategy],
            prefix_identities,
            programs,
            executor,
        )
        lanes.append(lane)
        all_custody.extend(custody)
        write_json(TARGET, f"{STRATEGIES.index(strategy) + 1}-candidate-ledger.json", lane)

    write_json(TARGET, "training-custody.json", {
        "authorized_training_prefix_open_ceiling": 24,
        "authorized_training_prefix_opens": len(all_custody),
        "rows": all_custody,
        "scientific_runs": 3,
        "scientific_retries": 0,
        "test_input_accesses": 0,
        "test_output_accesses": 0,
        "test_suffix_bytes_read": 0,
        "protected_task_accesses": 0,
        "source_task_accesses": 0,
        "quarantined_task_accesses": 0,
    })
    write_json(TARGET, "adversarial-validation.json", adversarial_matrix())
    readiness = solver_readiness(lanes)
    write_json(TARGET, "solver-readiness.json", readiness)
    dispositions = Counter(
        task["disposition"] for lane in lanes for task in lane["tasks"]
    )
    terminal = {
        "terminal_token": "COMPLETE_WITH_FINDINGS",
        "task_dispositions": dict(sorted(dispositions.items())),
        "tasks": sum(dispositions.values()),
        "training_prefix_opens": len(all_custody),
        "scientific_runs": 3,
        "scientific_retries": 0,
        "candidate_execution_ceiling_per_task": CANDIDATE_CEILING,
        "hosted_model_calls": 0,
        "solver_integration": False,
        "lifecycle_changes": 0,
        "elapsed_seconds": round(time.monotonic() - started, 6),
    }
    write_json(TARGET, "terminal-summary.json", terminal)
    write_json(TARGET, "zero-effects.json", {
        "admissions": 0,
        "corpus_changes": 0,
        "external_hosted_model_calls": 0,
        "frozen_issue_1470_pr_1471_lane_inspections": 0,
        "frozen_issue_1470_pr_1471_lane_mutations": 0,
        "lifecycle_changes": 0,
        "new_primitives": 0,
        "paper_claims": 0,
        "protected_task_accesses": 0,
        "public_api_changes": 0,
        "runtime_answer_emissions": 0,
        "solver_integrations": 0,
        "split_changes": 0,
        "test_input_accesses": 0,
        "test_output_accesses": 0,
    })
    write_json(
        TARGET,
        "evidence-index.json",
        evidence_index(TARGET, frozenset({"evidence-index.json"})),
    )
    return terminal


if __name__ == "__main__":
    print(json.dumps(run_once(), sort_keys=True))
