"""Validate and run the corrected Issue #1496 offline contest package."""

from __future__ import annotations

import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time


SCHEMA = "arc-skill-engine.issue-1490-private.v1"
MANIFEST_NAME = "package-manifest.json"
EXPECTED_FREEZE = {
    "candidate_manifest_blob": "a58a7da0877ac9a82e999806877221559fc30a40",
    "candidate_tree": "b906c29eb31a812ef902164976bb3a5f92276408",
    "governed_commit": "aca2546078b3d125beaabb48a3b2616559e97dc0",
    "governed_tree": "c2149dd01bc80be1f8264b79e8fff413eef9c04e",
    "puzzle_runner_blob": "4aff7eaac27ff3988aa75d58eba844bbaff32308",
}
EXPECTED_AUTHORITY = {
    "issue": 1496,
    "option": "OPTION_1",
    "owner_selection_comment_id": 5307695309,
}
EXPECTED_PACKAGE_ID = "issue-1496-offline-contest-package-v3"
FORBIDDEN_IMPORT_ROOTS = {
    "aiohttp",
    "ftplib",
    "http",
    "httpx",
    "imaplib",
    "nntplib",
    "openai",
    "poplib",
    "requests",
    "smtplib",
    "socket",
    "ssl",
    "telnetlib",
    "urllib",
    "webbrowser",
    "xmlrpc",
}
PROCESS_IMPORT_ROOTS = {
    "_posixsubprocess",
    "_winapi",
    "asyncio",
    "concurrent",
    "multiprocessing",
    "nt",
    "platform",
    "posix",
    "pty",
    "subprocess",
}
COMMON_ALLOWED_IMPORT_ROOTS = {
    "__future__",
    "arc_skill_engine",
    "collections",
    "dataclasses",
    "enum",
    "hashlib",
    "itertools",
    "json",
    "pathlib",
    "sys",
    "time",
    "typing",
}
ROLE_ALLOWED_IMPORT_ROOTS = {
    "entrypoint": COMMON_ALLOWED_IMPORT_ROOTS | {"argparse", "ast", "os", "subprocess"},
    "python_source": COMMON_ALLOWED_IMPORT_ROOTS,
    "worker": COMMON_ALLOWED_IMPORT_ROOTS | {"ctypes", "os", "resource"},
}
OS_PROCESS_ATTRIBUTES = {
    "execl",
    "execle",
    "execlp",
    "execlpe",
    "execv",
    "execve",
    "execvp",
    "execvpe",
    "fork",
    "forkpty",
    "popen",
    "posix_spawn",
    "posix_spawnp",
    "spawnl",
    "spawnle",
    "spawnlp",
    "spawnlpe",
    "spawnv",
    "spawnve",
    "spawnvp",
    "spawnvpe",
    "startfile",
    "system",
}
DYNAMIC_CAPABILITY_CALLS = {
    "__import__",
    "compile",
    "delattr",
    "eval",
    "exec",
    "getattr",
    "globals",
    "locals",
    "setattr",
    "vars",
}
FORBIDDEN_REFLECTION_ATTRIBUTES = {
    "__class__",
    "__dict__",
    "__getattribute__",
    "__globals__",
    "__import__",
    "__subclasses__",
    "modules",
}
WORKER_SAFE_CTYPES_ATTRIBUTES = {
    "DWORD",
    "GetCurrentProcess",
    "GetProcessMemoryInfo",
    "PeakWorkingSetSize",
    "Structure",
    "byref",
    "c_size_t",
    "kernel32",
    "psapi",
    "size_t",
    "sizeof",
    "windll",
}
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
    "pty.spawn",
    "subprocess.Popen",
}
PROCESS_AUDIT_PREFIXES = (
    "_posixsubprocess.",
    "_winapi.",
    "multiprocessing.",
    "pty.",
    "subprocess.",
)
PROCESS_AUDIT_TOKENS = (
    "createprocess",
    "exec",
    "fork",
    "launch",
    "popen",
    "shellexecute",
    "spawn",
    "startfile",
    "system",
)
MAX_CHALLENGE_BYTES = 32 * 1024 * 1024
MAX_WORKER_BYTES = 16 * 1024 * 1024
_AUTHORIZED_WORKER_LAUNCH: list[tuple[tuple[str, ...], str, dict[str, str]] | None] = [
    None
]
_AUTHORIZED_WORKER_LAUNCH_STAGE = ["idle"]


class PackageViolation(RuntimeError):
    """Fail-closed package, input, broker, or finalizer violation."""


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
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise PackageViolation("DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def load_json_bytes(raw: bytes, *, code: str) -> object:
    try:
        return json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_object_without_duplicates,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PackageViolation(f"{code}:JSON") from error


def _safe_member(root: Path, value: object) -> Path:
    if not isinstance(value, str) or not value:
        raise PackageViolation("MANIFEST_MEMBER_PATH_TYPE")
    pure = PurePosixPath(value)
    if pure.is_absolute() or ".." in pure.parts or "." in pure.parts:
        raise PackageViolation("MANIFEST_MEMBER_PATH_ESCAPE")
    try:
        path = (root / Path(*pure.parts)).resolve(strict=True)
    except OSError as error:
        raise PackageViolation("MANIFEST_MEMBER_PATH_BOUNDARY") from error
    if root not in path.parents or path.is_symlink() or not path.is_file():
        raise PackageViolation("MANIFEST_MEMBER_PATH_BOUNDARY")
    return path


def _is_process_creation_event(event: str) -> bool:
    lowered = event.casefold()
    return event in PROCESS_AUDIT_EVENTS or (
        (
            lowered.startswith("os.")
            or any(lowered.startswith(prefix) for prefix in PROCESS_AUDIT_PREFIXES)
        )
        and any(token in lowered for token in PROCESS_AUDIT_TOKENS)
    )


def _is_external_capability_event(event: str) -> bool:
    return (
        event.startswith("socket.")
        or event == "http.client.connect"
        or _is_process_creation_event(event)
        or event.startswith("ctypes.")
    )


def _matches_worker_launch(arguments: tuple[object, ...]) -> bool:
    expected = _AUTHORIZED_WORKER_LAUNCH[0]
    if expected is None or len(arguments) != 4:
        return False
    command, cwd, environment = expected
    executable, actual_command, actual_cwd, actual_environment = arguments
    if os.name == "nt":
        command_matches = actual_command == subprocess.list2cmdline(list(command))
        executable_matches = executable in {None, sys.executable}
    else:
        command_matches = tuple(actual_command) == command if isinstance(
            actual_command, (list, tuple)
        ) else False
        executable_matches = executable in {None, sys.executable, command[0]}
    return (
        executable_matches
        and command_matches
        and str(actual_cwd) == cwd
        and actual_environment == environment
    )


def _parent_audit(event: str, arguments: tuple[object, ...]) -> None:
    if (
        event == "subprocess.Popen"
        and _AUTHORIZED_WORKER_LAUNCH_STAGE[0] == "pending"
        and _matches_worker_launch(arguments)
    ):
        _AUTHORIZED_WORKER_LAUNCH_STAGE[0] = "popen"
        return
    if _AUTHORIZED_WORKER_LAUNCH_STAGE[0] == "popen" and event in {
        "_posixsubprocess.fork_exec",
        "_winapi.CreateProcess",
        "os.posix_spawn",
        "os.posix_spawnp",
    }:
        _AUTHORIZED_WORKER_LAUNCH_STAGE[0] = "low_level"
        return
    if _is_external_capability_event(event):
        raise RuntimeError("offline package blocked an external capability")


def _install_parent_audit_guard() -> None:
    sys.addaudithook(_parent_audit)


def _qualified_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _qualified_name(node.value, aliases)
        return f"{base}.{node.attr}" if base else None
    return None


def _source_aliases(tree: ast.Module) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for imported in node.names:
                aliases[imported.asname or imported.name.split(".")[0]] = imported.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for imported in node.names:
                if imported.name == "*":
                    continue
                aliases[imported.asname or imported.name] = (
                    f"{node.module}.{imported.name}"
                )
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            value = node.value
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            qualified = _qualified_name(value, aliases) if value is not None else None
            if qualified is None:
                continue
            for target in targets:
                if isinstance(target, ast.Name) and target.id not in aliases:
                    aliases[target.id] = qualified
                    changed = True
    return aliases


def _fixed_worker_launch_call(node: ast.Call) -> bool:
    if not (
        isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
        and node.func.attr == "run"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.List)
    ):
        return False
    command = node.args[0].elts
    if len(command) != 4:
        return False
    worker_path = command[3].args[0] if (
        isinstance(command[3], ast.Call) and len(command[3].args) == 1
    ) else None
    fixed_command = (
        isinstance(command[0], ast.Attribute)
        and isinstance(command[0].value, ast.Name)
        and command[0].value.id == "sys"
        and command[0].attr == "executable"
        and all(
            isinstance(command[index], ast.Constant)
            and command[index].value == expected
            for index, expected in ((1, "-I"), (2, "-B"))
        )
        and isinstance(command[3], ast.Call)
        and isinstance(command[3].func, ast.Name)
        and command[3].func.id == "str"
        and isinstance(worker_path, ast.BinOp)
        and isinstance(worker_path.op, ast.Div)
        and isinstance(worker_path.left, ast.Name)
        and worker_path.left.id == "root"
        and isinstance(worker_path.right, ast.Constant)
        and worker_path.right.value == "task_worker.py"
    )
    keywords = {keyword.arg: keyword.value for keyword in node.keywords}
    return fixed_command and set(keywords) == {
        "capture_output",
        "check",
        "cwd",
        "env",
        "input",
        "timeout",
    } and isinstance(keywords["capture_output"], ast.Constant) and (
        keywords["capture_output"].value is True
    ) and isinstance(keywords["check"], ast.Constant) and (
        keywords["check"].value is False
    ) and isinstance(keywords["cwd"], ast.Name) and (
        keywords["cwd"].id == "root"
    ) and isinstance(keywords["env"], ast.Name) and (
        keywords["env"].id == "environment"
    ) and isinstance(keywords["input"], ast.Name) and (
        keywords["input"].id == "request"
    ) and isinstance(keywords["timeout"], ast.Name) and (
        keywords["timeout"].id == "timeout_seconds"
    )


def _audit_payload_source(path: Path, *, role: str) -> None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    except (UnicodeDecodeError, SyntaxError) as error:
        raise PackageViolation("SOURCE_PARSE") from error
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    forbidden = roots & FORBIDDEN_IMPORT_ROOTS
    if forbidden:
        raise PackageViolation("SOURCE_NETWORK_IMPORT")
    process_roots = roots & PROCESS_IMPORT_ROOTS
    if process_roots - ({"subprocess"} if role == "entrypoint" else set()):
        raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
    allowed_roots = ROLE_ALLOWED_IMPORT_ROOTS.get(role)
    if allowed_roots is None or roots - allowed_roots:
        raise PackageViolation("SOURCE_IMPORT_NOT_ALLOWLISTED")
    aliases = _source_aliases(tree)
    fixed_launches = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "os" and any(
                imported.name in OS_PROCESS_ATTRIBUTES for imported in node.names
            ):
                raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
            if node.module == "subprocess" and any(
                imported.name not in {"TimeoutExpired", "list2cmdline"}
                for imported in node.names
            ):
                raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
            if node.module == "ctypes" and any(
                imported.name != "wintypes" for imported in node.names
            ):
                raise PackageViolation("SOURCE_NATIVE_CAPABILITY")
        if isinstance(node, ast.Name) and node.id in DYNAMIC_CAPABILITY_CALLS | {
            "__builtins__"
        }:
            raise PackageViolation("SOURCE_DYNAMIC_EXECUTION")
        if isinstance(node, ast.Attribute):
            qualified = _qualified_name(node, aliases)
            parts = qualified.split(".") if qualified else []
            root = parts[0] if parts else ""
            attribute = parts[-1] if parts else node.attr
            if attribute in FORBIDDEN_REFLECTION_ATTRIBUTES and not (
                role in {"entrypoint", "worker"}
                and qualified == "sys.addaudithook"
            ):
                raise PackageViolation("SOURCE_DYNAMIC_EXECUTION")
            if root == "os" and attribute in OS_PROCESS_ATTRIBUTES:
                raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
            if root in PROCESS_IMPORT_ROOTS and root != "subprocess":
                raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
            if root == "subprocess" and attribute not in {
                "TimeoutExpired",
                "list2cmdline",
                "run",
            }:
                raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
            if root == "ctypes" and (
                role != "worker" or attribute not in WORKER_SAFE_CTYPES_ATTRIBUTES
            ):
                raise PackageViolation("SOURCE_NATIVE_CAPABILITY")
        if isinstance(node, ast.Call):
            qualified = _qualified_name(node.func, aliases)
            if (
                isinstance(node.func, ast.Name)
                and node.func.id in DYNAMIC_CAPABILITY_CALLS
            ) or qualified in DYNAMIC_CAPABILITY_CALLS:
                raise PackageViolation("SOURCE_DYNAMIC_EXECUTION")
            if qualified in {"sys.audit", "sys.addaudithook"} and not (
                role in {"entrypoint", "worker"} and qualified == "sys.addaudithook"
            ):
                raise PackageViolation("SOURCE_DYNAMIC_EXECUTION")
            if qualified == "subprocess.run":
                if role != "entrypoint" or not _fixed_worker_launch_call(node):
                    raise PackageViolation("SOURCE_PROCESS_CAPABILITY")
                fixed_launches += 1
    if role == "entrypoint" and fixed_launches != 1:
        raise PackageViolation("SOURCE_FIXED_WORKER_BOUNDARY")
    if role != "entrypoint" and fixed_launches:
        raise PackageViolation("SOURCE_PROCESS_CAPABILITY")


def validate_package(root: Path) -> dict[str, object]:
    root = root.resolve(strict=True)
    if root.is_symlink() or not root.is_dir():
        raise PackageViolation("PACKAGE_ROOT")
    manifest_path = root / MANIFEST_NAME
    manifest = load_json_bytes(manifest_path.read_bytes(), code="MANIFEST")
    if not isinstance(manifest, dict):
        raise PackageViolation("MANIFEST_TYPE")
    if manifest.get("schema") != SCHEMA or manifest.get("document_kind") != "package_manifest":
        raise PackageViolation("MANIFEST_SCHEMA")
    if manifest.get("freeze") != EXPECTED_FREEZE:
        raise PackageViolation("MANIFEST_FREEZE")
    if (
        manifest.get("authority") != EXPECTED_AUTHORITY
        or manifest.get("package_id") != EXPECTED_PACKAGE_ID
    ):
        raise PackageViolation("MANIFEST_AUTHORITY")
    members = manifest.get("members")
    if not isinstance(members, list) or not members:
        raise PackageViolation("MANIFEST_MEMBERS")
    paths = [row.get("path") for row in members if isinstance(row, dict)]
    if len(paths) != len(members) or paths != sorted(paths) or len(set(paths)) != len(paths):
        raise PackageViolation("MANIFEST_MEMBER_ORDER")
    declared: set[str] = set()
    for row in members:
        if not isinstance(row, dict) or set(row) != {"bytes", "path", "role", "sha256"}:
            raise PackageViolation("MANIFEST_MEMBER_SHAPE")
        path = _safe_member(root, row["path"])
        relative = path.relative_to(root).as_posix()
        declared.add(relative)
        raw = path.read_bytes()
        if row["bytes"] != len(raw) or row["sha256"] != sha256_bytes(raw):
            raise PackageViolation("MANIFEST_MEMBER_IDENTITY")
        if row["role"] in {"entrypoint", "python_source", "worker"}:
            _audit_payload_source(path, role=row["role"])
    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.name != MANIFEST_NAME
    }
    if actual != declared:
        raise PackageViolation("PACKAGE_UNDECLARED_OR_MISSING_MEMBER")
    if any(path.is_symlink() for path in root.rglob("*")):
        raise PackageViolation("PACKAGE_SYMLINK")
    return manifest


def _validate_grid(value: object, code: str) -> list[list[int]]:
    if (
        not isinstance(value, list)
        or not value
        or len(value) > 30
        or not all(isinstance(row, list) and row and len(row) <= 30 for row in value)
    ):
        raise PackageViolation(f"{code}:GRID_SHAPE")
    width = len(value[0])
    if any(len(row) != width for row in value):
        raise PackageViolation(f"{code}:GRID_RECTANGULAR")
    if any(type(cell) is not int or not 0 <= cell <= 9 for row in value for cell in row):
        raise PackageViolation(f"{code}:GRID_CELL")
    return value


def validate_challenge(value: object, *, max_tasks: int) -> dict[str, dict[str, object]]:
    if not isinstance(value, dict) or not value or len(value) > max_tasks:
        raise PackageViolation("CHALLENGE_TASK_COUNT")
    tasks: dict[str, dict[str, object]] = {}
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
        tasks[task_id] = task
    return tasks


def validate_submission(
    value: object, challenge: dict[str, dict[str, object]]
) -> dict[str, list[dict[str, list[list[int]]]]]:
    if not isinstance(value, dict) or set(value) != set(challenge):
        raise PackageViolation("SUBMISSION_TASK_ROWS")
    result: dict[str, list[dict[str, list[list[int]]]]] = {}
    for task_id in sorted(challenge):
        rows = value[task_id]
        tests = challenge[task_id]["test"]
        if not isinstance(rows, list) or len(rows) != len(tests):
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


def decode_worker_response(raw: bytes, *, expected_tests: int) -> dict[str, object]:
    if len(raw) > MAX_WORKER_BYTES:
        raise PackageViolation("WORKER_RESPONSE_BYTES")
    value = load_json_bytes(raw, code="WORKER_RESPONSE")
    required = {
        "attempted_candidates",
        "document_kind",
        "hosted_model_called",
        "input_sha256",
        "network_events",
        "peak_rss_bytes",
        "predictions",
        "schema",
        "selected_identity",
        "selected_source",
        "status",
        "test_outputs_accessed",
        "worker_request_sha256",
    }
    if not isinstance(value, dict) or set(value) != required:
        raise PackageViolation("WORKER_RESPONSE_SHAPE")
    if value["schema"] != SCHEMA or value["document_kind"] != "worker_response":
        raise PackageViolation("WORKER_RESPONSE_SCHEMA")
    if value["hosted_model_called"] is not False or value["test_outputs_accessed"] is not False:
        raise PackageViolation("WORKER_BOUNDARY")
    if value["network_events"] != 0:
        raise PackageViolation("WORKER_NETWORK_EVENT")
    if type(value["attempted_candidates"]) is not int or value["attempted_candidates"] < 0:
        raise PackageViolation("WORKER_CANDIDATE_COUNT")
    if type(value["peak_rss_bytes"]) is not int or value["peak_rss_bytes"] < 0:
        raise PackageViolation("WORKER_MEMORY")
    if value["status"] == "solved":
        predictions = value["predictions"]
        if not isinstance(predictions, list) or len(predictions) != expected_tests:
            raise PackageViolation("WORKER_PREDICTION_COUNT")
        for index, prediction in enumerate(predictions):
            _validate_grid(prediction, f"WORKER_PREDICTION_{index}")
    return value


def _fallback_rows(task: dict[str, object]) -> list[dict[str, list[list[int]]]]:
    return [
        {"attempt_1": pair["input"], "attempt_2": pair["input"]}
        for pair in task["test"]
    ]


def _worker_environment() -> dict[str, str]:
    value = {
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONHASHSEED": "0",
        "TZ": "UTC",
    }
    if os.name == "nt":
        for name in ("SYSTEMROOT", "WINDIR"):
            if name in os.environ:
                value[name] = os.environ[name]
    return value


def _atomic_write(path: Path, raw: bytes, *, replace: bool) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    if temporary.exists() or (path.exists() and not replace):
        raise PackageViolation("ATOMIC_OUTPUT_EXISTS")
    try:
        with temporary.open("xb") as target:
            target.write(raw)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise PackageViolation("ATOMIC_OUTPUT_WRITE") from error


def _checkpoint(
    manifest_sha256: str,
    task_metrics: list[dict[str, object]],
) -> dict[str, object]:
    rows = [
        {
            key: row[key]
            for key in (
                "attempted_candidates",
                "error_code",
                "latency_ms",
                "peak_rss_bytes",
                "selected_identity",
                "selected_source",
                "task_id",
                "terminal_disposition",
            )
        }
        for row in task_metrics
    ]
    return {
        "completed_task_count": len(rows),
        "completed_task_ids": [row["task_id"] for row in rows],
        "document_kind": "task_checkpoint",
        "package_manifest_sha256": manifest_sha256,
        "schema": SCHEMA,
        "tasks": rows,
        "terminal_counts": dict(
            sorted(Counter(row["terminal_disposition"] for row in rows).items())
        ),
    }


def execute_task(
    root: Path,
    task: dict[str, object],
    *,
    timeout_seconds: float,
) -> tuple[list[dict[str, list[list[int]]]], dict[str, object]]:
    request = canonical({"task": task})
    started = time.perf_counter_ns()
    disposition = "EXECUTION_FAILURE"
    worker: dict[str, object] | None = None
    error_code: str | None = None
    command = (sys.executable, "-I", "-B", str(root / "task_worker.py"))
    environment = _worker_environment()
    try:
        _AUTHORIZED_WORKER_LAUNCH[0] = (command, str(root), environment)
        _AUTHORIZED_WORKER_LAUNCH_STAGE[0] = "pending"
        process = subprocess.run(
            [sys.executable, "-I", "-B", str(root / "task_worker.py")],
            input=request,
            capture_output=True,
            check=False,
            cwd=root,
            env=environment,
            timeout=timeout_seconds,
        )
        if _AUTHORIZED_WORKER_LAUNCH_STAGE[0] not in {"popen", "low_level"}:
            raise PackageViolation("WORKER_LAUNCH_AUDIT_MISSING")
        if process.returncode != 0 or process.stderr:
            raise PackageViolation("WORKER_PROCESS")
        worker = decode_worker_response(process.stdout, expected_tests=len(task["test"]))
        if worker["status"] == "solved":
            rows = [
                {"attempt_1": prediction, "attempt_2": prediction}
                for prediction in worker["predictions"]
            ]
            disposition = "SOLVED"
        else:
            rows = _fallback_rows(task)
            disposition = f"FALLBACK_{str(worker['status']).upper()}"
    except subprocess.TimeoutExpired:
        rows = _fallback_rows(task)
        disposition = "TIMEOUT"
        error_code = "WORKER_TIMEOUT"
    except (OSError, PackageViolation) as error:
        rows = _fallback_rows(task)
        error_code = str(error) if isinstance(error, PackageViolation) else type(error).__name__
    finally:
        _AUTHORIZED_WORKER_LAUNCH[0] = None
        _AUTHORIZED_WORKER_LAUNCH_STAGE[0] = "idle"
    elapsed_ms = round((time.perf_counter_ns() - started) / 1_000_000, 3)
    metrics = {
        "attempted_candidates": worker["attempted_candidates"] if worker else 0,
        "error_code": error_code,
        "input_sha256": worker["input_sha256"] if worker else sha256_bytes(request),
        "latency_ms": elapsed_ms,
        "peak_rss_bytes": worker["peak_rss_bytes"] if worker else 0,
        "selected_identity": worker["selected_identity"] if worker else None,
        "selected_source": worker["selected_source"] if worker else None,
        "terminal_disposition": disposition,
    }
    return rows, metrics


def run_package(
    root: Path,
    challenge_path: Path,
    work_directory: Path,
    *,
    max_tasks: int,
    timeout_seconds: float,
) -> dict[str, object]:
    manifest = validate_package(root)
    challenge_path = challenge_path.resolve(strict=True)
    if challenge_path.is_symlink() or not challenge_path.is_file() or root in challenge_path.parents:
        raise PackageViolation("CHALLENGE_PATH")
    raw = challenge_path.read_bytes()
    if len(raw) > MAX_CHALLENGE_BYTES:
        raise PackageViolation("CHALLENGE_BYTES")
    challenge = validate_challenge(load_json_bytes(raw, code="CHALLENGE"), max_tasks=max_tasks)
    work_directory = work_directory.resolve(strict=True)
    if work_directory.is_symlink() or not work_directory.is_dir() or root in work_directory.parents:
        raise PackageViolation("WORK_DIRECTORY_PATH")
    checkpoint_path = work_directory / "checkpoint.json"
    submission_path = work_directory / "submission.json"
    metrics_path = work_directory / "metrics.json"
    if any(work_directory.iterdir()):
        raise PackageViolation("OUTPUT_EXISTS")
    submission: dict[str, object] = {}
    task_metrics = []
    run_started = time.perf_counter_ns()
    for task_id in sorted(challenge):
        rows, metrics = execute_task(
            root,
            challenge[task_id],
            timeout_seconds=timeout_seconds,
        )
        submission[task_id] = rows
        task_metrics.append({"task_id": task_id, **metrics})
        _atomic_write(
            checkpoint_path,
            canonical(_checkpoint(digest(root / MANIFEST_NAME), task_metrics)),
            replace=checkpoint_path.exists(),
        )
    validated = validate_submission(submission, challenge)
    submission_bytes = canonical(validated)
    deterministic_rows = [
        {
            key: row[key]
            for key in (
                "attempted_candidates",
                "error_code",
                "input_sha256",
                "selected_identity",
                "selected_source",
                "task_id",
                "terminal_disposition",
            )
        }
        for row in task_metrics
    ]
    deterministic_projection = {
        "submission_sha256": sha256_bytes(submission_bytes),
        "tasks": deterministic_rows,
    }
    package_bytes = sum(row["bytes"] for row in manifest["members"]) + (
        root / MANIFEST_NAME
    ).stat().st_size
    dependency_bytes = sum(
        row["bytes"] for row in manifest["members"] if row["role"] == "python_source"
    )
    metrics = {
        "dependency_bytes": dependency_bytes,
        "deterministic_projection": deterministic_projection,
        "deterministic_projection_sha256": sha256_bytes(canonical(deterministic_projection)),
        "document_kind": "package_metrics",
        "package_bytes": package_bytes,
        "package_manifest_sha256": digest(root / MANIFEST_NAME),
        "peak_rss_bytes": max((row["peak_rss_bytes"] for row in task_metrics), default=0),
        "schema": SCHEMA,
        "submission_rows": sum(len(rows) for rows in validated.values()),
        "task_count": len(validated),
        "tasks": task_metrics,
        "terminal_counts": dict(sorted(Counter(row["terminal_disposition"] for row in task_metrics).items())),
        "wall_time_ms": round((time.perf_counter_ns() - run_started) / 1_000_000, 3),
    }
    _atomic_write(submission_path, submission_bytes, replace=False)
    _atomic_write(metrics_path, canonical(metrics), replace=False)
    return metrics


def main() -> None:
    _install_parent_audit_guard()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--challenge", type=Path)
    parser.add_argument("--work-directory", type=Path)
    parser.add_argument("--max-tasks", type=int, default=240)
    parser.add_argument("--task-timeout-seconds", type=float, default=120.0)
    arguments = parser.parse_args()
    root = Path(__file__).resolve().parent
    if arguments.validate_only:
        if arguments.challenge is not None or arguments.work_directory is not None:
            raise PackageViolation("VALIDATE_ONLY_ARGUMENTS")
        manifest = validate_package(root)
        print(
            canonical(
                {
                    "document_kind": "package_validation",
                    "manifest_sha256": digest(root / MANIFEST_NAME),
                    "member_count": len(manifest["members"]),
                    "result": "PASS",
                    "schema": SCHEMA,
                }
            ).decode("utf-8"),
            end="",
        )
        return
    if arguments.challenge is None or arguments.work_directory is None:
        raise PackageViolation("RUN_ARGUMENTS")
    if type(arguments.max_tasks) is not int or not 1 <= arguments.max_tasks <= 240:
        raise PackageViolation("MAX_TASKS")
    if not 0.001 <= arguments.task_timeout_seconds <= 600.0:
        raise PackageViolation("TASK_TIMEOUT")
    run_package(
        root,
        arguments.challenge,
        arguments.work_directory,
        max_tasks=arguments.max_tasks,
        timeout_seconds=arguments.task_timeout_seconds,
    )


if __name__ == "__main__":
    try:
        sys.dont_write_bytecode = True
        main()
    except PackageViolation as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2) from None
