"""Isolated deterministic worker for the corrected Issue #1496 package."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys


SCHEMA = "arc-skill-engine.issue-1490-private.v1"
MAX_STDIN_BYTES = 32 * 1024 * 1024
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
SAFE_WINDOWS_CTYPES_LIBRARIES = {"kernel32", "psapi"}
SAFE_WINDOWS_CTYPES_SYMBOLS = {
    "GetCurrentProcess",
    "GetLastError",
    "GetProcessMemoryInfo",
}
_BLOCKED_EXTERNAL_EVENTS = [0]


def _canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def _peak_rss_bytes() -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            handle, ctypes.byref(counters), counters.cb
        ):
            return 0
        return int(counters.PeakWorkingSetSize)
    import resource

    value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return value if sys.platform == "darwin" else value * 1024


def _is_process_creation_event(event: str) -> bool:
    lowered = event.casefold()
    return event in PROCESS_AUDIT_EVENTS or (
        (
            lowered.startswith("os.")
            or any(lowered.startswith(prefix) for prefix in PROCESS_AUDIT_PREFIXES)
        )
        and any(token in lowered for token in PROCESS_AUDIT_TOKENS)
    )


def _is_safe_windows_ctypes_event(
    event: str, arguments: tuple[object, ...]
) -> bool:
    if os.name != "nt":
        return False
    if event == "ctypes.dlopen":
        return len(arguments) == 1 and arguments[0] in SAFE_WINDOWS_CTYPES_LIBRARIES
    if event in {"ctypes.dlsym", "ctypes.dlsym/handle"}:
        return bool(arguments) and arguments[-1] in SAFE_WINDOWS_CTYPES_SYMBOLS
    return False


def _runtime_audit(event: str, arguments: tuple[object, ...]) -> None:
    blocked = (
        event.startswith("socket.")
        or event == "http.client.connect"
        or _is_process_creation_event(event)
        or (
            event.startswith("ctypes.")
            and not _is_safe_windows_ctypes_event(event, arguments)
        )
    )
    if blocked:
        _BLOCKED_EXTERNAL_EVENTS[0] += 1
        raise RuntimeError("offline package blocked an external capability")


def install_runtime_audit_guard() -> None:
    """Install the irreversible worker guard; exposed for isolated probes only."""

    sys.addaudithook(_runtime_audit)


def _main() -> None:
    sys.dont_write_bytecode = True
    _BLOCKED_EXTERNAL_EVENTS[0] = 0
    install_runtime_audit_guard()
    raw = sys.stdin.buffer.read(MAX_STDIN_BYTES + 1)
    if len(raw) > MAX_STDIN_BYTES:
        raise ValueError("worker request exceeds the fixed byte limit")
    request = json.loads(raw.decode("utf-8", errors="strict"))
    if not isinstance(request, dict) or set(request) != {"task"}:
        raise ValueError("worker request shape is invalid")
    root = Path(__file__).resolve().parent
    source = (root / "src").resolve(strict=True)
    release = (root / "corpus/candidate-v0.7").resolve(strict=True)
    if root not in source.parents or root not in release.parents:
        raise ValueError("worker package path escaped")
    sys.path.insert(0, str(source))
    from arc_skill_engine._internal.puzzle_runner_v1 import run_puzzle
    from arc_skill_engine._internal.solver_episode_v1 import EpisodeBudget

    result = run_puzzle(
        request["task"],
        candidate_release=release,
        budget=EpisodeBudget(200, 600, 2_000, 5.0),
    ).value
    response = {
        "attempted_candidates": result["attempted_candidates"],
        "document_kind": "worker_response",
        "hosted_model_called": result["hosted_model"]["called"],
        "input_sha256": result["input_sha256"],
        "network_events": _BLOCKED_EXTERNAL_EVENTS[0],
        "peak_rss_bytes": _peak_rss_bytes(),
        "predictions": result["predictions"],
        "schema": SCHEMA,
        "selected_identity": result["selected_identity"],
        "selected_source": result["selected_source"],
        "status": result["status"],
        "test_outputs_accessed": result["test_outputs_accessed"],
        "worker_request_sha256": hashlib.sha256(raw).hexdigest(),
    }
    sys.stdout.buffer.write(_canonical(response))


if __name__ == "__main__":
    try:
        _main()
    except Exception as error:
        failure = {
            "document_kind": "worker_failure",
            "error_type": type(error).__name__,
            "schema": SCHEMA,
        }
        sys.stdout.buffer.write(_canonical(failure))
