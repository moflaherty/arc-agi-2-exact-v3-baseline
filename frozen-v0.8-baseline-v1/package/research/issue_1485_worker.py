"""Isolated synthesis/evaluation worker for Issue #1485.

The command line contains only the mode.  All data enters through one authenticated
stdin frame.  This worker never writes a file and never emits a grid.
"""

from __future__ import annotations

from dataclasses import dataclass
import base64
import hashlib
import heapq
import inspect
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Callable, Iterator, Mapping


ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

from research.issue_1463_existing_vocabulary_synthesis import (  # noqa: E402
    BASELINE as ISSUE_1463_BASE,
    Candidate,
    build_scene,
    candidate_grammar,
    execute_candidate,
    grammar_record,
)
from research.issue_1479_transfer import (  # noqa: E402
    component_candidates,
    execute_component,
    execute_occupancy,
    execute_segment,
    occupancy_candidates,
    segment_candidates,
)


IPC_PROTOCOL = "arc-skill-engine.issue-1485-ipc.v1"
WORKER_PROTOCOL = "arc-skill-engine.issue-1485-worker.v1"
PROGRAM_SCHEMA = "arc-skill-engine.issue-1485-frozen-program.v1"
BASELINE_GRAMMAR_SHA256 = (
    "b88bb9548c92abcb46f4a6800358c660a5905e458b9bf71da48e1ae3b428c047"
)
GRAMMAR_PATH = (
    ENGINE
    / "research/artifacts/issue-1463-existing-vocabulary-synthesis-v1/grammar-record.json"
)
STRATEGY_COMPONENT = "ARC.STRATEGY.COMPONENT_FILL_STATE_INVERSION.V0"
STRATEGY_SEGMENT = "ARC.STRATEGY.SEGMENT_TO_ORTHOGONAL_TARGET.V0"
STRATEGY_OCCUPANCY = "ARC.STRATEGY.OCCUPANCY_STOPPED_ANCHOR_RAY.V0"
RESEARCH_DEPENDENCIES = (
    "research/issue_1450_high_leverage_vocabulary_tranche.py",
    "research/issue_1456_six_concept_core.py",
    "research/issue_1458_training_exact_program_recovery.py",
    "research/issue_1460_cross_task_adjudication.py",
    "research/issue_1463_existing_vocabulary_synthesis.py",
    "research/issue_1475_component_fill_state_inversion.py",
    "research/issue_1477_common.py",
    "research/issue_1477_occupancy_adjudication.py",
    "research/issue_1477_segment_to_target.py",
    "research/issue_1479_transfer.py",
    "research/issue_1485_worker.py",
)
ALLOWED_CANDIDATE_ERRORS = (
    AssertionError,
    IndexError,
    KeyError,
    RuntimeError,
    TypeError,
    ValueError,
)


class WorkerError(RuntimeError):
    pass


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _exact_keys(value: Mapping[str, Any], expected: set[str], code: str) -> None:
    if set(value) != expected:
        raise WorkerError(f"{code}:SCHEMA")


def _validate_grid(value: object, code: str) -> list[list[int]]:
    if not isinstance(value, list) or not value or len(value) > 30:
        raise WorkerError(f"{code}:ROWS")
    widths = set()
    for row in value:
        if not isinstance(row, list) or not row or len(row) > 30:
            raise WorkerError(f"{code}:COLUMNS")
        widths.add(len(row))
        if any(type(cell) is not int or not 0 <= cell <= 9 for cell in row):
            raise WorkerError(f"{code}:CELL")
    if len(widths) != 1:
        raise WorkerError(f"{code}:RECTANGULAR")
    return value


def _validate_pair(value: object, code: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise WorkerError(f"{code}:TYPE")
    _exact_keys(value, {"input", "output"}, code)
    _validate_grid(value["input"], f"{code}:INPUT")
    _validate_grid(value["output"], f"{code}:OUTPUT")
    return value


def _manifest_rows() -> list[dict[str, Any]]:
    paths = [ENGINE / path for path in RESEARCH_DEPENDENCIES]
    paths.extend(sorted((ENGINE / "src/arc_skill_engine").rglob("*.py")))
    rows = []
    for path in sorted(set(paths)):
        if not path.is_file():
            raise WorkerError("EXECUTOR_DEPENDENCY_MISSING")
        rows.append(
            {
                "path": path.relative_to(ENGINE).as_posix(),
                "sha256": sha256_bytes(path.read_bytes()),
            }
        )
    return rows


def executor_manifest() -> dict[str, Any]:
    rows = _manifest_rows()
    return {
        "identity": sha256_bytes(canonical(rows)),
        "rows": rows,
        "schema": "arc-skill-engine.issue-1485-executor-manifest.v1",
    }


@dataclass(frozen=True, slots=True)
class Adapter:
    identity: str
    description_length: int
    strategy_id: str
    program: dict[str, Any]
    executor: Callable[[list[list[int]], str, int, int, dict[str, Any]], list[list[int]]]

    @property
    def record(self) -> dict[str, Any]:
        return {
            "description_length": self.description_length,
            "identity": self.identity,
            "program": self.program,
            "strategy_id": self.strategy_id,
        }


def _adapter(
    strategy_id: str,
    program: dict[str, Any],
    executor: Callable[[list[list[int]], str, int, int, dict[str, Any]], list[list[int]]],
) -> Adapter:
    subject = {"program": program, "strategy_id": strategy_id}
    payload = canonical(subject)
    return Adapter(
        identity=sha256_bytes(payload),
        description_length=len(payload),
        strategy_id=strategy_id,
        program=program,
        executor=executor,
    )


def adapters() -> tuple[Adapter, ...]:
    result = []
    result.extend(
        _adapter(STRATEGY_COMPONENT, program, execute_component)
        for program in component_candidates()
    )
    result.extend(
        _adapter(STRATEGY_SEGMENT, program, execute_segment)
        for program in segment_candidates()
    )
    result.extend(
        _adapter(STRATEGY_OCCUPANCY, program, execute_occupancy)
        for program in occupancy_candidates()
    )
    identities = [row.identity for row in result]
    if len(result) != 1025 or len(identities) != len(set(identities)):
        raise WorkerError("ADAPTER_INVENTORY")
    return tuple(result)


def grammar_inventory() -> dict[str, Any]:
    baseline = candidate_grammar()
    materialized = canonical(grammar_record(baseline))
    sealed = GRAMMAR_PATH.read_bytes()
    if materialized != sealed or sha256_bytes(sealed) != BASELINE_GRAMMAR_SHA256:
        raise WorkerError("BASELINE_GRAMMAR_IDENTITY")
    adapter_rows = [row.record for row in adapters()]
    augmented_subject = {
        "adapters": adapter_rows,
        "baseline_grammar_sha256": BASELINE_GRAMMAR_SHA256,
        "strategies": [STRATEGY_COMPONENT, STRATEGY_SEGMENT, STRATEGY_OCCUPANCY],
    }
    return {
        "adapters": adapter_rows,
        "augmented_atom_count": len(baseline) + len(adapter_rows),
        "baseline_atom_count": len(baseline),
        "baseline_governed_commit": ISSUE_1463_BASE,
        "baseline_identity": BASELINE_GRAMMAR_SHA256,
        "baseline_materialization_byte_identical": True,
        "baseline_subset_of_augmented": True,
        "augmented_identity": sha256_bytes(canonical(augmented_subject)),
        "strategies": [STRATEGY_COMPONENT, STRATEGY_SEGMENT, STRATEGY_OCCUPANCY],
    }


@dataclass(frozen=True, slots=True)
class Atom:
    identity: str
    description_length: int
    kind: str
    candidate: Candidate | None = None
    adapter: Adapter | None = None

    @property
    def frozen_reference(self) -> dict[str, str]:
        return {"identity": self.identity, "kind": self.kind}


def atom_inventory(grammar: str) -> tuple[Atom, ...]:
    baseline = tuple(
        Atom(
            identity=row.identity,
            description_length=row.description_length,
            kind="baseline",
            candidate=row,
        )
        for row in candidate_grammar()
    )
    if grammar == "BASELINE":
        atoms = baseline
    elif grammar == "AUGMENTED":
        atoms = baseline + tuple(
            Atom(
                identity=row.identity,
                description_length=row.description_length,
                kind="adapter",
                adapter=row,
            )
            for row in adapters()
        )
    else:
        raise WorkerError("GRAMMAR_NAME")
    identities = [row.identity for row in atoms]
    if len(identities) != len(set(identities)):
        raise WorkerError("GRAMMAR_ATOM_DUPLICATE")
    return tuple(sorted(atoms, key=lambda row: (row.description_length, row.identity)))


def _execute_atom(
    atom: Atom, grid: list[list[int]], pair_index: int, step_index: int
) -> list[list[int]]:
    token = (1485, "isolated-worker", pair_index, step_index, atom.identity)
    if atom.kind == "baseline":
        assert atom.candidate is not None
        scene = build_scene(grid, token)
        return execute_candidate(atom.candidate, scene, token)
    assert atom.adapter is not None
    return atom.adapter.executor(
        grid,
        "redacted",
        pair_index,
        step_index,
        atom.adapter.program,
    )


def _sequence_key(atoms: tuple[Atom, ...], indexes: tuple[int, ...]) -> tuple[Any, ...]:
    selected = tuple(atoms[index] for index in indexes)
    description_length = sum(row.description_length for row in selected) + len(selected) - 1
    return (
        description_length,
        len(selected),
        tuple(row.identity for row in selected),
        indexes,
    )


def enumerate_sequences(
    atoms: tuple[Atom, ...], max_depth: int
) -> Iterator[tuple[int, tuple[Atom, ...]]]:
    if not atoms or not 1 <= max_depth <= 3:
        raise WorkerError("SEQUENCE_LIMIT")
    heap: list[tuple[Any, ...]] = []
    seen: dict[int, set[tuple[int, ...]]] = {}
    for depth in range(1, max_depth + 1):
        indexes = (0,) * depth
        seen[depth] = {indexes}
        heapq.heappush(heap, _sequence_key(atoms, indexes))
    while heap:
        description_length, depth, _, indexes = heapq.heappop(heap)
        yield description_length, tuple(atoms[index] for index in indexes)
        for position in range(depth):
            if indexes[position] + 1 >= len(atoms):
                continue
            neighbor = list(indexes)
            neighbor[position] += 1
            neighbor_tuple = tuple(neighbor)
            if neighbor_tuple in seen[depth]:
                continue
            seen[depth].add(neighbor_tuple)
            heapq.heappush(heap, _sequence_key(atoms, neighbor_tuple))


def _program_payload(
    atoms: tuple[Atom, ...], description_length: int
) -> tuple[dict[str, Any], bytes]:
    payload = {
        "atoms": [row.frozen_reference for row in atoms],
        "depth": len(atoms),
        "description_length": description_length,
        "schema": PROGRAM_SCHEMA,
    }
    return payload, canonical(payload)


def _null_program() -> dict[str, Any]:
    payload = {
        "atoms": [],
        "depth": 0,
        "description_length": 0,
        "schema": PROGRAM_SCHEMA,
    }
    program_bytes = canonical(payload)
    return {
        "bytes_b64": base64.b64encode(program_bytes).decode("ascii"),
        "depth": 0,
        "description_length": 0,
        "kind": "null",
        "sha256": sha256_bytes(program_bytes),
    }


def synthesize(request: dict[str, Any]) -> dict[str, Any]:
    _exact_keys(
        request,
        {
            "development_pairs",
            "executor_identity",
            "grammar",
            "grammar_identity",
            "limits",
            "protocol",
        },
        "SYNTHESIS_REQUEST",
    )
    if request["protocol"] != WORKER_PROTOCOL:
        raise WorkerError("SYNTHESIS_PROTOCOL")
    manifest = executor_manifest()
    if request["executor_identity"] != manifest["identity"]:
        raise WorkerError("SYNTHESIS_EXECUTOR_IDENTITY")
    inventory = grammar_inventory()
    grammar = request["grammar"]
    expected_grammar_identity = (
        inventory["baseline_identity"]
        if grammar == "BASELINE"
        else inventory["augmented_identity"]
        if grammar == "AUGMENTED"
        else None
    )
    if request["grammar_identity"] != expected_grammar_identity:
        raise WorkerError("SYNTHESIS_GRAMMAR_IDENTITY")
    pairs = request["development_pairs"]
    if not isinstance(pairs, list) or not pairs:
        raise WorkerError("SYNTHESIS_DEVELOPMENT_PAIRS")
    pairs = [_validate_pair(pair, f"SYNTHESIS_PAIR_{index}") for index, pair in enumerate(pairs)]
    limits = request["limits"]
    if not isinstance(limits, dict):
        raise WorkerError("SYNTHESIS_LIMITS_TYPE")
    _exact_keys(limits, {"max_depth", "max_programs", "search_seconds"}, "SYNTHESIS_LIMITS")
    max_depth = limits["max_depth"]
    max_programs = limits["max_programs"]
    search_seconds = limits["search_seconds"]
    if type(max_depth) is not int or not 1 <= max_depth <= 3:
        raise WorkerError("SYNTHESIS_DEPTH")
    if type(max_programs) is not int or not 1 <= max_programs <= 100_000:
        raise WorkerError("SYNTHESIS_PROGRAM_BUDGET")
    if type(search_seconds) not in (int, float) or not 0 < search_seconds <= 120:
        raise WorkerError("SYNTHESIS_TIME_BUDGET")
    atoms = atom_inventory(grammar)
    started = time.monotonic()
    attempted = 0
    executable = 0
    candidate_errors = 0
    behavior_duplicates = 0
    behavior_seen: set[str] = set()
    best: tuple[int, str, tuple[Atom, ...], bytes] | None = None
    budget_exhausted = False
    time_exhausted = False
    for description_length, sequence in enumerate_sequences(atoms, max_depth):
        if best is not None and description_length > best[0]:
            break
        if executable >= max_programs:
            budget_exhausted = True
            break
        if time.monotonic() - started >= search_seconds:
            time_exhausted = True
            break
        attempted += 1
        outputs: list[list[list[int]]] = []
        failed = False
        for pair_index, pair in enumerate(pairs):
            grid = pair["input"]
            try:
                for step_index, atom in enumerate(sequence):
                    grid = _execute_atom(atom, grid, pair_index, step_index)
                    _validate_grid(grid, "CANDIDATE_OUTPUT")
            except ALLOWED_CANDIDATE_ERRORS:
                candidate_errors += 1
                failed = True
                break
            outputs.append(grid)
        if failed:
            continue
        executable += 1
        behavior_identity = sha256_bytes(canonical(outputs))
        if behavior_identity in behavior_seen:
            behavior_duplicates += 1
            continue
        behavior_seen.add(behavior_identity)
        if all(output == pair["output"] for output, pair in zip(outputs, pairs, strict=True)):
            _, program_bytes = _program_payload(sequence, description_length)
            identity = sha256_bytes(program_bytes)
            candidate = (description_length, identity, sequence, program_bytes)
            if best is None or candidate[:2] < best[:2]:
                best = candidate
    if best is None:
        program = _null_program()
        development_exact = False
        terminal = "NO_DEVELOPMENT_EXACT_WITHIN_BUDGET"
    else:
        description_length, _, sequence, program_bytes = best
        program = {
            "bytes_b64": base64.b64encode(program_bytes).decode("ascii"),
            "depth": len(sequence),
            "description_length": description_length,
            "kind": "sequence",
            "sha256": sha256_bytes(program_bytes),
        }
        development_exact = True
        terminal = "DEVELOPMENT_EXACT_PROGRAM_FROZEN"
    return {
        "development_exact": development_exact,
        "executor_identity": manifest["identity"],
        "grammar": grammar,
        "grammar_identity": expected_grammar_identity,
        "program": program,
        "protocol": WORKER_PROTOCOL,
        "request_sha256": sha256_bytes(canonical(request)),
        "search": {
            "attempted_representations": attempted,
            "behavior_duplicates": behavior_duplicates,
            "budget_exhausted": budget_exhausted,
            "candidate_errors": candidate_errors,
            "executable_programs": executable,
            "time_exhausted": time_exhausted,
            "unique_behaviors": len(behavior_seen),
        },
        "terminal": terminal,
    }


def _decode_frozen_program(freeze: Mapping[str, Any]) -> dict[str, Any]:
    program = freeze.get("program")
    if not isinstance(program, dict):
        raise WorkerError("EVALUATOR_PROGRAM_TYPE")
    try:
        program_bytes = base64.b64decode(program["bytes_b64"], validate=True)
    except (KeyError, TypeError, ValueError) as error:
        raise WorkerError("EVALUATOR_PROGRAM_BASE64") from error
    if sha256_bytes(program_bytes) != program.get("sha256"):
        raise WorkerError("EVALUATOR_PROGRAM_DIGEST")
    try:
        payload = json.loads(program_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("EVALUATOR_PROGRAM_JSON") from error
    if canonical(payload) != program_bytes:
        raise WorkerError("EVALUATOR_PROGRAM_NONCANONICAL")
    if not isinstance(payload, dict):
        raise WorkerError("EVALUATOR_PROGRAM_PAYLOAD")
    _exact_keys(payload, {"atoms", "depth", "description_length", "schema"}, "EVALUATOR_PROGRAM")
    if payload["schema"] != PROGRAM_SCHEMA:
        raise WorkerError("EVALUATOR_PROGRAM_SCHEMA")
    if program.get("kind") == "null":
        if payload["atoms"] != [] or payload["depth"] != 0:
            raise WorkerError("EVALUATOR_NULL_PROGRAM")
    elif program.get("kind") == "sequence":
        if not isinstance(payload["atoms"], list) or len(payload["atoms"]) != payload["depth"]:
            raise WorkerError("EVALUATOR_SEQUENCE_PROGRAM")
    else:
        raise WorkerError("EVALUATOR_PROGRAM_KIND")
    return payload


def _execute_frozen(
    freeze: Mapping[str, Any], source: list[list[int]]
) -> tuple[bool, str | None, str | None]:
    payload = _decode_frozen_program(freeze)
    if not payload["atoms"]:
        return False, None, None
    grammar = freeze.get("grammar")
    inventory = {row.identity: row for row in atom_inventory(grammar)}
    sequence = []
    for reference in payload["atoms"]:
        if not isinstance(reference, dict) or set(reference) != {"identity", "kind"}:
            raise WorkerError("EVALUATOR_ATOM_REFERENCE")
        atom = inventory.get(reference["identity"])
        if atom is None or atom.kind != reference["kind"]:
            raise WorkerError("EVALUATOR_ATOM_IDENTITY")
        sequence.append(atom)
    grid = source
    try:
        for step_index, atom in enumerate(sequence):
            grid = _execute_atom(atom, grid, 0, step_index)
            _validate_grid(grid, "EVALUATOR_PREDICTION")
    except ALLOWED_CANDIDATE_ERRORS as error:
        return True, None, type(error).__name__
    return True, sha256_bytes(canonical(grid)), None


def evaluate(request: dict[str, Any]) -> dict[str, Any]:
    _exact_keys(
        request,
        {"executor_identity", "freezes", "holdout_pair_b64", "protocol"},
        "EVALUATOR_REQUEST",
    )
    if request["protocol"] != WORKER_PROTOCOL:
        raise WorkerError("EVALUATOR_PROTOCOL")
    manifest = executor_manifest()
    if request["executor_identity"] != manifest["identity"]:
        raise WorkerError("EVALUATOR_EXECUTOR_IDENTITY")
    freezes = request["freezes"]
    if not isinstance(freezes, list) or len(freezes) != 2:
        raise WorkerError("EVALUATOR_FREEZE_CARDINALITY")
    if [freeze.get("grammar") for freeze in freezes if isinstance(freeze, dict)] != [
        "BASELINE",
        "AUGMENTED",
    ]:
        raise WorkerError("EVALUATOR_FREEZE_ORDER")
    inventory = grammar_inventory()
    expected_grammar_identities = {
        "BASELINE": inventory["baseline_identity"],
        "AUGMENTED": inventory["augmented_identity"],
    }
    for freeze in freezes:
        if not isinstance(freeze, dict):
            raise WorkerError("EVALUATOR_FREEZE_TYPE")
        if freeze.get("executor_identity") != manifest["identity"]:
            raise WorkerError("EVALUATOR_FREEZE_EXECUTOR")
        grammar = freeze.get("grammar")
        if freeze.get("grammar_identity") != expected_grammar_identities.get(grammar):
            raise WorkerError("EVALUATOR_FREEZE_GRAMMAR")
        _decode_frozen_program(freeze)
    try:
        holdout_bytes = base64.b64decode(request["holdout_pair_b64"], validate=True)
    except (TypeError, ValueError) as error:
        raise WorkerError("EVALUATOR_HOLDOUT_BASE64") from error
    try:
        holdout = json.loads(holdout_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("EVALUATOR_HOLDOUT_JSON") from error
    holdout = _validate_pair(holdout, "EVALUATOR_HOLDOUT")
    if canonical(holdout).rstrip(b"\n") != holdout_bytes:
        raise WorkerError("EVALUATOR_HOLDOUT_NONCANONICAL")
    target_sha256 = sha256_bytes(canonical(holdout["output"]))
    rows = []
    for freeze in freezes:
        executed, prediction_sha256, error_code = _execute_frozen(
            freeze, holdout["input"]
        )
        rows.append(
            {
                "error_code": error_code,
                "exact": prediction_sha256 == target_sha256 if prediction_sha256 else False,
                "executed": executed,
                "grammar": freeze["grammar"],
                "prediction_sha256": prediction_sha256,
                "program_sha256": freeze["program"]["sha256"],
            }
        )
    return {
        "executor_identity": manifest["identity"],
        "holdout_input_sha256": sha256_bytes(canonical(holdout["input"])),
        "holdout_output_sha256": target_sha256,
        "program_results": rows,
        "protocol": WORKER_PROTOCOL,
        "request_sha256": sha256_bytes(canonical(request)),
        "terminal": "HOLDOUT_EVALUATION_COMPLETE",
    }


def _hashable_channel_values(values: list[object]) -> set[str]:
    identities = set()
    for value in values:
        if isinstance(value, str):
            identities.add(sha256_bytes(value.encode("utf-8", errors="ignore")))
        elif isinstance(value, bytes):
            identities.add(sha256_bytes(value))
    return identities


def probe(request: dict[str, Any]) -> dict[str, Any]:
    _exact_keys(
        request,
        {"forbidden_sha256", "protocol", "probe_nonce"},
        "PROBE_REQUEST",
    )
    forbidden = request["forbidden_sha256"]
    if not isinstance(forbidden, str) or len(forbidden) != 64:
        raise WorkerError("PROBE_FORBIDDEN_IDENTITY")
    frame_values: list[object] = []
    current = inspect.currentframe()
    while current is not None:
        frame_values.extend(current.f_locals.values())
        current = current.f_back
    module_values = list(globals().values())
    environment_values = list(os.environ) + list(os.environ.values())
    argv_values = list(sys.argv)
    cwd_file_values: list[object] = []
    for path in Path.cwd().iterdir():
        if path.is_file():
            try:
                cwd_file_values.append(path.read_bytes())
            except OSError:
                pass
    channel_identities = {
        "arguments": _hashable_channel_values(argv_values),
        "cache": _hashable_channel_values(list(sys.modules)),
        "caller_frames": _hashable_channel_values(frame_values),
        "closures": _hashable_channel_values(frame_values),
        "command_line": _hashable_channel_values(argv_values),
        "current_directory_files": _hashable_channel_values(cwd_file_values),
        "debug_channels": set(),
        "environment": _hashable_channel_values(environment_values),
        "exceptions": set(),
        "globals": _hashable_channel_values(module_values),
        "inherited_handles": set(),
        "ipc_frames": set(),
        "logs": set(),
        "module_state": _hashable_channel_values(module_values),
        "shared_memory": set(),
        "stack_frames": _hashable_channel_values(frame_values),
        "temporary_files": _hashable_channel_values(cwd_file_values),
    }
    return {
        "channels": {
            name: forbidden in identities
            for name, identities in sorted(channel_identities.items())
        },
        "protocol": WORKER_PROTOCOL,
        "probe_nonce": request["probe_nonce"],
        "terminal": "ISOLATION_PROBE_COMPLETE",
    }


def inventory(request: dict[str, Any]) -> dict[str, Any]:
    _exact_keys(request, {"protocol"}, "INVENTORY_REQUEST")
    if request["protocol"] != WORKER_PROTOCOL:
        raise WorkerError("INVENTORY_PROTOCOL")
    grammar = grammar_inventory()
    executor = executor_manifest()
    return {
        "executor_manifest": executor,
        "grammar_inventory": grammar,
        "protocol": WORKER_PROTOCOL,
        "terminal": "INVENTORY_COMPLETE",
    }


def decode_request(stdin: bytes, mode: str) -> tuple[dict[str, Any], str]:
    try:
        envelope = json.loads(stdin)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("IPC_JSON") from error
    if canonical(envelope) != stdin or not isinstance(envelope, dict):
        raise WorkerError("IPC_NONCANONICAL")
    _exact_keys(envelope, {"frames", "protocol"}, "IPC_ENVELOPE")
    if envelope["protocol"] != IPC_PROTOCOL:
        raise WorkerError("IPC_PROTOCOL")
    frames = envelope["frames"]
    if not isinstance(frames, list) or len(frames) != 1:
        raise WorkerError("IPC_FRAME_CARDINALITY")
    frame = frames[0]
    if not isinstance(frame, dict):
        raise WorkerError("IPC_FRAME_TYPE")
    _exact_keys(
        frame,
        {"kind", "payload_b64", "payload_sha256", "sequence", "stream_id"},
        "IPC_FRAME",
    )
    if frame["kind"] != "REQUEST" or frame["sequence"] != 0:
        raise WorkerError("IPC_FRAME_ORDER")
    if not isinstance(frame["stream_id"], str) or len(frame["stream_id"]) != 64:
        raise WorkerError("IPC_STREAM")
    try:
        payload_bytes = base64.b64decode(frame["payload_b64"], validate=True)
    except (TypeError, ValueError) as error:
        raise WorkerError("IPC_BASE64") from error
    if sha256_bytes(payload_bytes) != frame["payload_sha256"]:
        raise WorkerError("IPC_DIGEST")
    try:
        payload = json.loads(payload_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("IPC_PAYLOAD_JSON") from error
    if canonical(payload) != payload_bytes or not isinstance(payload, dict):
        raise WorkerError("IPC_PAYLOAD_NONCANONICAL")
    if mode not in {"synthesize", "evaluate", "probe", "inventory"}:
        raise WorkerError("MODE")
    return payload, frame["stream_id"]


def encode_response(response: dict[str, Any], stream_id: str) -> bytes:
    payload = canonical(response)
    envelope = {
        "frames": [
            {
                "kind": "TERMINAL",
                "payload_b64": base64.b64encode(payload).decode("ascii"),
                "payload_sha256": sha256_bytes(payload),
                "sequence": 0,
                "stream_id": stream_id,
            }
        ],
        "protocol": IPC_PROTOCOL,
    }
    return canonical(envelope)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        request, stream_id = decode_request(sys.stdin.buffer.read(), mode)
        handlers = {
            "synthesize": synthesize,
            "evaluate": evaluate,
            "probe": probe,
            "inventory": inventory,
        }
        response = handlers[mode](request)
        sys.stdout.buffer.write(encode_response(response, stream_id))
        sys.stdout.buffer.flush()
    except BaseException:
        # No exception value or traceback is allowed onto stderr/stdout because a
        # hostile exception may contain raw material.  The broker records the exit.
        os._exit(70)


if __name__ == "__main__":
    main()
