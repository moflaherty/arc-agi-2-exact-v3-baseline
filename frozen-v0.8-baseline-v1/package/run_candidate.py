"""Run the exact frozen v0.8 engine as a fail-closed offline Kaggle package."""

from __future__ import annotations

import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
from typing import Any


SCHEMA = "arc-skill-engine.issue-1515-offline-package.v1"
MANIFEST_NAME = "package-manifest.json"
PREFERENCE_NAME = "baseline-preferences.json"
EXPECTED_PACKAGE_ID = "issue-1515-frozen-v0.8-offline-kaggle-baseline-v1"
EXPECTED_AUTHORITY = {
    "issue": 1515,
    "option": "OPTION_1",
    "owner_comment_id": 5315735318,
}
EXPECTED_FREEZE = {
    "candidate_release_manifest_sha256": (
        "77ecb98402792bfb01332813d7cecbce0300ea1e876e7ba92e1be43f86f1067c"
    ),
    "engine_manifest_identity": (
        "7f204b77738bb891d819f4be97ee637f14b27ec046cfc9959b065029ba32f285"
    ),
    "engine_source_sha256": (
        "38859b526a690dcf987e97af3defab669b56a84f80d60bfc3ab69259a62f1c4f"
    ),
    "governed_commit": "1fc2ee3c9e7e0d008c76551f359f6c2fcb15ceec",
    "governed_tree": "07e2ab0a5975f27a43aff76e01efcb686ea6386f",
    "pr_1509_head": "4e859828284791a0d8b3be1e5f64713f23e4b00c",
    "pr_1509_merge": "b6d314d8758a08bef2b666f9e0d4099e5499c648",
    "pr_1511_merge": "1fc2ee3c9e7e0d008c76551f359f6c2fcb15ceec",
}
FORBIDDEN_IMPORT_ROOTS = {
    "aiohttp",
    "ftplib",
    "httpx",
    "imaplib",
    "kaggle",
    "nntplib",
    "openai",
    "poplib",
    "requests",
    "smtplib",
    "socket",
    "telnetlib",
    "urllib",
    "webbrowser",
    "xmlrpc",
}
NETWORK_AUDIT_PREFIXES = (
    "socket.",
    "urllib.",
    "http.client.",
    "ftplib.",
)
PROCESS_AUDIT_PREFIXES = (
    "subprocess.",
    "multiprocessing.",
    "pty.",
)
PROCESS_AUDIT_EVENTS = {
    "os.exec",
    "os.fork",
    "os.forkpty",
    "os.posix_spawn",
    "os.posix_spawnp",
    "os.spawn",
    "os.startfile",
    "os.startfile/2",
    "os.system",
}
MAX_CHALLENGE_BYTES = 64 * 1024 * 1024
MAX_TASKS = 240


class PackageViolation(RuntimeError):
    """A stable fail-closed code without sensitive values."""


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _object_without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise PackageViolation("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def load_json_bytes(raw: bytes, code: str) -> object:
    try:
        return json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_object_without_duplicates,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PackageViolation(f"{code}:JSON") from error


def _safe_member(root: Path, relative: object) -> Path:
    if not isinstance(relative, str) or not relative:
        raise PackageViolation("MANIFEST_MEMBER_PATH_TYPE")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or "." in pure.parts or ".." in pure.parts:
        raise PackageViolation("MANIFEST_MEMBER_PATH_ESCAPE")
    try:
        path = (root / Path(*pure.parts)).resolve(strict=True)
    except OSError as error:
        raise PackageViolation("MANIFEST_MEMBER_PATH_BOUNDARY") from error
    if root not in path.parents or path.is_symlink() or not path.is_file():
        raise PackageViolation("MANIFEST_MEMBER_PATH_BOUNDARY")
    return path


def _audit_python_source(path: Path) -> set[str]:
    try:
        source = path.read_text(encoding="utf-8", errors="strict")
        tree = ast.parse(source, filename=path.name)
    except (OSError, UnicodeDecodeError, SyntaxError) as error:
        raise PackageViolation("PYTHON_SOURCE_PARSE") from error
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".", 1)[0])
    if roots & FORBIDDEN_IMPORT_ROOTS:
        raise PackageViolation("FORBIDDEN_IMPORT")
    return roots


def validate_package(root: Path) -> dict[str, Any]:
    try:
        root = root.resolve(strict=True)
    except OSError as error:
        raise PackageViolation("PACKAGE_ROOT") from error
    if not root.is_dir() or root.is_symlink():
        raise PackageViolation("PACKAGE_ROOT")
    manifest_path = root / MANIFEST_NAME
    manifest = load_json_bytes(manifest_path.read_bytes(), "MANIFEST")
    if not isinstance(manifest, dict):
        raise PackageViolation("MANIFEST_TYPE")
    if manifest.get("schema") != SCHEMA or manifest.get("document_kind") != "package_manifest":
        raise PackageViolation("MANIFEST_SCHEMA")
    if manifest.get("package_id") != EXPECTED_PACKAGE_ID:
        raise PackageViolation("MANIFEST_PACKAGE_ID")
    if manifest.get("authority") != EXPECTED_AUTHORITY:
        raise PackageViolation("MANIFEST_AUTHORITY")
    if manifest.get("freeze") != EXPECTED_FREEZE:
        raise PackageViolation("MANIFEST_FREEZE")
    members = manifest.get("members")
    if not isinstance(members, list) or not members:
        raise PackageViolation("MANIFEST_MEMBERS")
    paths = [row.get("path") for row in members if isinstance(row, dict)]
    if len(paths) != len(members) or paths != sorted(paths) or len(set(paths)) != len(paths):
        raise PackageViolation("MANIFEST_MEMBER_ORDER")
    declared: set[str] = set()
    for row in members:
        if not isinstance(row, dict) or set(row) != {
            "bytes",
            "git_blob_sha1",
            "path",
            "role",
            "sha256",
        }:
            raise PackageViolation("MANIFEST_MEMBER_SHAPE")
        path = _safe_member(root, row["path"])
        raw = path.read_bytes()
        if row["bytes"] != len(raw) or row["sha256"] != sha256_bytes(raw):
            raise PackageViolation("MANIFEST_MEMBER_IDENTITY")
        git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if row["git_blob_sha1"] != git_blob:
            raise PackageViolation("MANIFEST_GIT_BLOB_IDENTITY")
        relative = path.relative_to(root).as_posix()
        declared.add(relative)
        if relative.endswith(".py"):
            _audit_python_source(path)
    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.name != MANIFEST_NAME
    }
    if actual != declared or any(path.is_symlink() for path in root.rglob("*")):
        raise PackageViolation("PACKAGE_MEMBER_COVERAGE")
    member_tree = sha256_bytes(canonical(members))
    if manifest.get("membership_tree_sha256") != member_tree:
        raise PackageViolation("MANIFEST_MEMBERSHIP_TREE")
    return manifest


def _validate_grid(value: object, code: str) -> list[list[int]]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= 30
        or not all(isinstance(row, (list, tuple)) and 1 <= len(row) <= 30 for row in value)
    ):
        raise PackageViolation(f"{code}:GRID_SHAPE")
    width = len(value[0])
    if any(len(row) != width for row in value):
        raise PackageViolation(f"{code}:GRID_RECTANGULAR")
    if any(type(cell) is not int or not 0 <= cell <= 9 for row in value for cell in row):
        raise PackageViolation(f"{code}:GRID_CELL")
    return [list(row) for row in value]


def validate_challenge(value: object, max_tasks: int) -> dict[str, dict[str, Any]]:
    if not isinstance(value, dict) or not 1 <= len(value) <= max_tasks:
        raise PackageViolation("CHALLENGE_TASK_COUNT")
    result: dict[str, dict[str, Any]] = {}
    for task_id in sorted(value):
        if (
            not isinstance(task_id, str)
            or not task_id
            or len(task_id) > 128
            or any(character in task_id for character in "/\\\x00\r\n")
        ):
            raise PackageViolation("CHALLENGE_TASK_ID")
        task = value[task_id]
        if not isinstance(task, dict) or set(task) != {"test", "train"}:
            raise PackageViolation("CHALLENGE_TASK_SHAPE")
        training = task["train"]
        tests = task["test"]
        if not isinstance(training, list) or not training or not isinstance(tests, list) or not tests:
            raise PackageViolation("CHALLENGE_PAIR_COUNT")
        for index, pair in enumerate(training):
            if not isinstance(pair, dict) or set(pair) != {"input", "output"}:
                raise PackageViolation("CHALLENGE_TRAIN_PAIR")
            _validate_grid(pair["input"], f"TRAIN_{index}_INPUT")
            _validate_grid(pair["output"], f"TRAIN_{index}_OUTPUT")
        for index, pair in enumerate(tests):
            if not isinstance(pair, dict) or set(pair) != {"input"}:
                raise PackageViolation("CHALLENGE_TEST_PAIR")
            _validate_grid(pair["input"], f"TEST_{index}_INPUT")
        result[task_id] = task
    return result


def validate_submission(
    value: object, challenge: dict[str, dict[str, Any]]
) -> dict[str, list[dict[str, list[list[int]]]]]:
    if not isinstance(value, dict) or set(value) != set(challenge):
        raise PackageViolation("SUBMISSION_TASK_ROWS")
    result: dict[str, list[dict[str, list[list[int]]]]] = {}
    for task_id in sorted(challenge):
        rows = value[task_id]
        if not isinstance(rows, list) or len(rows) != len(challenge[task_id]["test"]):
            raise PackageViolation("SUBMISSION_OUTPUT_ROWS")
        normalized = []
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != {"attempt_1", "attempt_2"}:
                raise PackageViolation("SUBMISSION_ATTEMPT_ROWS")
            normalized.append(
                {
                    "attempt_1": _validate_grid(row["attempt_1"], f"ATTEMPT_{index}_1"),
                    "attempt_2": _validate_grid(row["attempt_2"], f"ATTEMPT_{index}_2"),
                }
            )
        result[task_id] = normalized
    return result


def _load_preferences(root: Path) -> dict[str, dict[str, str | None]]:
    value = load_json_bytes((root / PREFERENCE_NAME).read_bytes(), "PREFERENCES")
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise PackageViolation("PREFERENCE_SCHEMA")
    if value.get("unknown_task_policy") != "NULL_BASELINE_PREFERENCE":
        raise PackageViolation("PREFERENCE_UNKNOWN_POLICY")
    rows = value.get("tasks")
    if not isinstance(rows, dict):
        raise PackageViolation("PREFERENCE_ROWS")
    expected_keys = {"selected_identity", "selected_source", "structural_key"}
    for task_id, preference in rows.items():
        if not isinstance(task_id, str) or not isinstance(preference, dict):
            raise PackageViolation("PREFERENCE_ROW")
        if set(preference) != expected_keys or any(
            item is not None and not isinstance(item, str) for item in preference.values()
        ):
            raise PackageViolation("PREFERENCE_ROW")
    return rows


def _runtime_audit(event: str, arguments: tuple[object, ...]) -> None:
    del arguments
    if (
        event in PROCESS_AUDIT_EVENTS
        or event.startswith(NETWORK_AUDIT_PREFIXES)
        or event.startswith(PROCESS_AUDIT_PREFIXES)
        or event.startswith("ctypes.")
    ):
        raise PackageViolation("OFFLINE_CAPABILITY_BLOCKED")


def _peak_rss_bytes() -> int:
    try:
        import resource
    except ImportError:
        return 0
    value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return value if sys.platform == "darwin" else value * 1024


def _write_once(path: Path, value: object) -> None:
    raw = canonical(value)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def run_package(
    root: Path,
    challenge_path: Path,
    work_directory: Path,
    *,
    max_tasks: int,
) -> dict[str, Any]:
    validate_package(root)
    root = root.resolve(strict=True)
    challenge_path = challenge_path.resolve(strict=True)
    work_directory = work_directory.resolve(strict=True)
    if (
        challenge_path.is_symlink()
        or not challenge_path.is_file()
        or root in challenge_path.parents
        or work_directory.is_symlink()
        or not work_directory.is_dir()
        or root in work_directory.parents
        or any(work_directory.iterdir())
    ):
        raise PackageViolation("RUNTIME_PATH_BOUNDARY")
    challenge_raw = challenge_path.read_bytes()
    if len(challenge_raw) > MAX_CHALLENGE_BYTES:
        raise PackageViolation("CHALLENGE_BYTES")
    challenge = validate_challenge(load_json_bytes(challenge_raw, "CHALLENGE"), max_tasks)
    preferences = _load_preferences(root)

    sys.path.insert(0, str(root / "src"))
    sys.path.insert(0, str(root))
    sys.addaudithook(_runtime_audit)
    from research.issue_1508_engine import (  # noqa: PLC0415
        BaselinePreference,
        CountBudget,
        solve_task,
    )

    release = (root / "corpus/candidate-v0.7").resolve(strict=True)
    if root not in release.parents:
        raise PackageViolation("RELEASE_PATH")
    null_preference = {
        "selected_identity": None,
        "selected_source": None,
        "structural_key": None,
    }
    submission: dict[str, object] = {}
    projection_rows = []
    terminal_counts: Counter[str] = Counter()
    binding_counts: Counter[str] = Counter()
    candidate_total = 0
    expansion_total = 0
    step_total = 0
    scientific_training_fit = 0
    test_count = 0
    started_wall = time.perf_counter_ns()
    started_cpu = time.process_time_ns()
    for task_id in sorted(challenge):
        task = challenge[task_id]
        training_pairs = tuple((pair["input"], pair["output"]) for pair in task["train"])
        test_inputs = tuple(pair["input"] for pair in task["test"])
        result = solve_task(
            task_id=task_id,
            training_pairs=training_pairs,
            test_inputs=test_inputs,
            release=release,
            budget=CountBudget(),
            baseline_preference=BaselinePreference(**preferences.get(task_id, null_preference)),
        )
        if (
            result.get("engine_schema") != "arc-skill-engine.issue-1508-count-engine.v1"
            or result.get("infrastructure_error") is not None
            or result.get("distinct_attempt_count") != 2
        ):
            raise PackageViolation("FROZEN_ENGINE_RESULT")
        attempts = result["attempts"]
        if not isinstance(attempts, list) or len(attempts) != 2:
            raise PackageViolation("FROZEN_ATTEMPT_COUNT")
        for attempt in attempts:
            predictions = attempt.get("predictions")
            if not isinstance(predictions, (list, tuple)) or len(predictions) != len(test_inputs):
                raise PackageViolation("FROZEN_PREDICTION_COUNT")
        rows = []
        for index in range(len(test_inputs)):
            rows.append(
                {
                    "attempt_1": _validate_grid(attempts[0]["predictions"][index], "ENGINE_1"),
                    "attempt_2": _validate_grid(attempts[1]["predictions"][index], "ENGINE_2"),
                }
            )
        submission[task_id] = rows
        test_count += len(rows)
        candidate_total += result["candidate_count"]
        expansion_total += result["expansion_count"]
        step_total += result["step_count"]
        scientific_training_fit += int(result["scientific_solved"])
        terminal_counts[result["terminal"]] += 1
        binding_counts.update(attempt["binding"] for attempt in attempts)
        projection_rows.append(
            {
                "attempts": [
                    {
                        key: attempt[key]
                        for key in (
                            "binding",
                            "candidate_identity",
                            "output_sha256",
                            "selected_rank",
                            "training_exact",
                        )
                    }
                    for attempt in attempts
                ],
                "candidate_count": result["candidate_count"],
                "distinct_attempt_count": result["distinct_attempt_count"],
                "expansion_count": result["expansion_count"],
                "scientific_solved": result["scientific_solved"],
                "step_count": result["step_count"],
                "task_id": task_id,
                "terminal": result["terminal"],
            }
        )
        del result
    normalized = validate_submission(submission, challenge)
    submission_bytes = canonical(normalized)
    metrics = {
        "attempts_per_test_input": 2,
        "binding_selection_counts": dict(sorted(binding_counts.items())),
        "candidate_count_total": candidate_total,
        "cpu_time_ms": round((time.process_time_ns() - started_cpu) / 1_000_000, 3),
        "deterministic_projection_sha256": sha256_bytes(canonical(projection_rows)),
        "document_kind": "offline_run_metrics",
        "expansion_count_total": expansion_total,
        "hosted_model_calls": 0,
        "internet_events": 0,
        "package_manifest_sha256": digest(root / MANIFEST_NAME),
        "peak_rss_bytes": _peak_rss_bytes(),
        "schema": SCHEMA,
        "scientific_training_fit_count": scientific_training_fit,
        "secret_reads": 0,
        "step_count_total": step_total,
        "submission_sha256": sha256_bytes(submission_bytes),
        "task_count": len(challenge),
        "terminal_counts": dict(sorted(terminal_counts.items())),
        "test_input_count": test_count,
        "wall_time_ms": round((time.perf_counter_ns() - started_wall) / 1_000_000, 3),
        "warnings": [],
    }
    with (work_directory / "submission.json").open("xb") as handle:
        handle.write(submission_bytes)
        handle.flush()
        os.fsync(handle.fileno())
    _write_once(work_directory / "run-metrics.json", metrics)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--challenge", type=Path)
    parser.add_argument("--max-tasks", type=int, default=MAX_TASKS)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--work-directory", type=Path)
    arguments = parser.parse_args()
    root = Path(__file__).resolve().parent
    if arguments.validate_only:
        if arguments.challenge is not None or arguments.work_directory is not None:
            raise PackageViolation("VALIDATE_ONLY_ARGUMENTS")
        manifest = validate_package(root)
        print(
            canonical(
                {
                    "manifest_sha256": digest(root / MANIFEST_NAME),
                    "member_count": len(manifest["members"]),
                    "result": "PASS",
                    "schema": SCHEMA,
                }
            ).decode(),
            end="",
        )
        return
    if arguments.challenge is None or arguments.work_directory is None:
        raise PackageViolation("RUN_ARGUMENTS")
    if type(arguments.max_tasks) is not int or not 1 <= arguments.max_tasks <= MAX_TASKS:
        raise PackageViolation("MAX_TASKS")
    metrics = run_package(
        root,
        arguments.challenge,
        arguments.work_directory,
        max_tasks=arguments.max_tasks,
    )
    print(
        canonical(
            {
                "deterministic_projection_sha256": metrics["deterministic_projection_sha256"],
                "manifest_sha256": metrics["package_manifest_sha256"],
                "result": "PASS",
                "schema": SCHEMA,
                "submission_sha256": metrics["submission_sha256"],
                "task_count": metrics["task_count"],
                "test_input_count": metrics["test_input_count"],
            }
        ).decode(),
        end="",
    )


if __name__ == "__main__":
    try:
        sys.dont_write_bytecode = True
        main()
    except PackageViolation as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2) from None
    except Exception as error:
        print(f"UNEXPECTED:{type(error).__name__}", file=sys.stderr)
        raise SystemExit(3) from None
