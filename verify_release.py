"""Verify the exact ARC-AGI-2 v3 public baseline release."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parent
EXPECTED_ARCHIVE = "b389b31b613a4ce566ad72234b0f3c2eefcc72c8987c604f7522bedcfe444f4c"
EXPECTED_PACKAGE_MANIFEST = "86389c0d009e585b989dac5df2196745a19491a1a827da8e25cd94edc64f8474"
EXPECTED_LICENSE = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"


class VerificationFailure(RuntimeError):
    pass


def canonical(value: object) -> bytes:
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise VerificationFailure(f"expected object: {path.name}")
    return value


def release_files() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(ROOT).parts
    }


def verify_inventory(name: str, *, exact: bool) -> dict[str, object]:
    manifest = load(ROOT / name)
    rows = manifest.get("files")
    if not isinstance(rows, list):
        raise VerificationFailure(f"{name} file rows")
    paths = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise VerificationFailure(f"{name} row")
        relative = PurePosixPath(row["path"])
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() == name:
            raise VerificationFailure(f"{name} path")
        path = ROOT.joinpath(*relative.parts)
        if path.stat().st_size != row.get("bytes") or digest(path) != row.get("sha256"):
            raise VerificationFailure(f"{name} identity: {relative}")
        paths.append(relative.as_posix())
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise VerificationFailure(f"{name} ordering")
    if exact and release_files() != set(paths) | {name}:
        raise VerificationFailure(f"{name} coverage")
    return manifest


def verify_package() -> dict[str, object]:
    package = ROOT / "baseline"
    archive = ROOT / "artifacts/package-v3.zip"
    manifest_path = package / "package-manifest.json"
    if digest(manifest_path) != EXPECTED_PACKAGE_MANIFEST or digest(archive) != EXPECTED_ARCHIVE:
        raise VerificationFailure("sealed identity")
    manifest = load(manifest_path)
    rows = manifest.get("members")
    if not isinstance(rows, list) or len(rows) != 155:
        raise VerificationFailure("package member count")
    expected = {"package-manifest.json": manifest_path.read_bytes()}
    for row in rows:
        relative = PurePosixPath(str(row["path"]))
        if relative.is_absolute() or ".." in relative.parts:
            raise VerificationFailure("package path")
        path = package.joinpath(*relative.parts)
        data = path.read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise VerificationFailure(f"package member: {relative}")
        expected[relative.as_posix()] = data
    actual = {
        path.relative_to(package).as_posix()
        for path in package.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    if actual != set(expected):
        raise VerificationFailure("package coverage")
    with zipfile.ZipFile(archive) as bundle:
        infos = bundle.infolist()
        if len(infos) != 156 or {info.filename for info in infos} != set(expected):
            raise VerificationFailure("archive coverage")
        for info in infos:
            relative = PurePosixPath(info.filename)
            if relative.is_absolute() or ".." in relative.parts or info.is_dir():
                raise VerificationFailure("archive member path")
            if bundle.read(info) != expected[info.filename]:
                raise VerificationFailure(f"archive member: {info.filename}")
    process = subprocess.run(
        [sys.executable, "-I", "-B", str(package / "run_candidate.py"), "--validate-only"],
        cwd=package,
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )
    if process.returncode != 0 or process.stderr:
        raise VerificationFailure("package validation process")
    result = json.loads(process.stdout)
    if result.get("result") != "PASS" or result.get("member_count") != 155:
        raise VerificationFailure("package validation result")
    return result


def verify_notebook() -> dict[str, object]:
    metadata = load(ROOT / "kaggle/kernel-metadata.json")
    if metadata != {
        "code_file": "arc-agi-2-exact-v3-baseline.ipynb",
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "dataset_sources": [],
        "enable_gpu": False,
        "enable_internet": False,
        "id": "moflaherty/arc-agi-2-exact-v3-baseline",
        "is_private": False,
        "kernel_sources": [],
        "kernel_type": "notebook",
        "language": "python",
        "model_sources": [],
        "title": "ARC-AGI-2 Exact v3 Baseline",
    }:
        raise VerificationFailure("kernel metadata")
    notebook = load(ROOT / "kaggle/arc-agi-2-exact-v3-baseline.ipynb")
    cells = notebook.get("cells")
    if not isinstance(cells, list) or len(cells) != 2 or cells[1].get("cell_type") != "code":
        raise VerificationFailure("notebook cells")
    code = "".join(cells[1]["source"])
    forbidden = ("import requests", "import socket", "import urllib", "http.client", "urlopen(")
    if any(token in code for token in forbidden):
        raise VerificationFailure("notebook network surface")
    marker = 'ARCHIVE_B64 = (\n'
    start = code.index(marker) + len(marker)
    end = code.index("\n)\n", start)
    encoded = "".join(line.strip().strip('"') for line in code[start:end].splitlines())
    import base64

    if hashlib.sha256(base64.b64decode(encoded)).hexdigest() != EXPECTED_ARCHIVE:
        raise VerificationFailure("notebook embedded archive")
    return {"code_bytes": len(code.encode()), "embedded_archive_sha256": EXPECTED_ARCHIVE}


def verify_publication_boundaries() -> dict[str, object]:
    files = release_files()
    forbidden_paths = (
        "private-source-snapshots",
        "conceptarc",
        "test_solutions",
        "test_challenges",
        "submission.json",
        "checkpoint.json",
        "metrics.json",
        "kaggle.json",
        ".env",
    )
    for path in files:
        lowered = path.lower()
        if any(token in lowered for token in forbidden_paths):
            raise VerificationFailure(f"forbidden public path: {path}")

    patterns = {
        "aws_access_key": re.compile(rb"AKIA[0-9A-Z]{16}"),
        "github_token": re.compile(rb"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}"),
        "private_key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        "kaggle_secret": re.compile(rb"KAGGLE_(?:KEY|API_TOKEN)\s*="),
        "machine_local_path": re.compile(rb"[A-Za-z]:\\\\Users\\\\"),
    }
    scanned = 0
    for relative in sorted(files):
        path = ROOT.joinpath(*PurePosixPath(relative).parts)
        data = path.read_bytes()
        scanned += len(data)
        for name, pattern in patterns.items():
            if pattern.search(data):
                raise VerificationFailure(f"{name} pattern: {relative}")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    attribution = (ROOT / "ATTRIBUTION.md").read_text(encoding="utf-8")
    required = (
        "Apache-2.0",
        "ConceptARC",
        "No raw ARC-AGI-2",
        "No legal-compliance or prize-eligibility guarantee",
    )
    if any(token not in readme for token in required):
        raise VerificationFailure("README provenance boundary")
    normalized_attribution = " ".join(attribution.split())
    if "Copyright 2019 ARC Prize Foundation" not in normalized_attribution:
        raise VerificationFailure("ARC-AGI-2 lineage notice")
    if "only rights the OWNER controls" not in normalized_attribution:
        raise VerificationFailure("winner-time rights boundary")
    return {
        "forbidden_path_matches": 0,
        "license_and_provenance": "PASS",
        "secret_pattern_matches": 0,
        "bytes_scanned": scanned,
    }


def dry_run_notebook() -> dict[str, object]:
    notebook = load(ROOT / "kaggle/arc-agi-2-exact-v3-baseline.ipynb")
    code = "".join(notebook["cells"][1]["source"])
    synthetic = {
        "synthetic_identity": {
            "test": [{"input": [[2]]}],
            "train": [{"input": [[1]], "output": [[1]]}],
        }
    }
    with tempfile.TemporaryDirectory(prefix="arc-v3-public-dry-run-") as raw:
        root = Path(raw)
        challenge = root / "synthetic_challenges.json"
        work = root / "work"
        script = root / "notebook.py"
        challenge.write_bytes(canonical(synthetic))
        work.mkdir()
        script.write_text(code, encoding="utf-8")
        environment = dict(os.environ)
        environment.update(
            {
                "ARC_CHALLENGE_PATH": str(challenge),
                "ARC_MAX_TASKS": "1",
                "ARC_TASK_TIMEOUT_SECONDS": "10",
                "ARC_WORK_ROOT": str(work),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )
        process = subprocess.run(
            [sys.executable, "-I", "-B", str(script)],
            cwd=root,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=120,
        )
        if process.returncode != 0 or process.stderr:
            raise VerificationFailure(
                f"notebook dry run: rc={process.returncode}; stderr={process.stderr!r}"
            )
        submission = load(work / "submission.json")
        if set(submission) != {"synthetic_identity"} or len(submission["synthetic_identity"]) != 1:
            raise VerificationFailure("notebook dry-run submission")
        return {
            "stdout_sha256": hashlib.sha256(process.stdout.encode()).hexdigest(),
            "submission_sha256": digest(work / "submission.json"),
        }


def verify(*, dry_run: bool) -> dict[str, object]:
    release = verify_inventory("RELEASE-MANIFEST.json", exact=True)
    baseline = verify_inventory("BASELINE-MANIFEST.json", exact=False)
    if digest(ROOT / "LICENSE") != EXPECTED_LICENSE:
        raise VerificationFailure("license identity")
    if (ROOT / ".gitattributes").read_bytes() != b"* -text\n":
        raise VerificationFailure("Git byte-preservation policy")
    package = verify_package()
    notebook = verify_notebook()
    result = {
        "baseline_manifest_sha256": digest(ROOT / "BASELINE-MANIFEST.json"),
        "boundaries": verify_publication_boundaries(),
        "document_kind": "public_release_verification",
        "dry_run": dry_run_notebook() if dry_run else None,
        "files": len(release["files"]) + 1,
        "package": package,
        "release_manifest_sha256": digest(ROOT / "RELEASE-MANIFEST.json"),
        "result": "PASS",
        "schema": release["schema"],
        "sealed_files": len(baseline["files"]),
        "notebook": notebook,
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    arguments = parser.parse_args()
    print(canonical(verify(dry_run=arguments.dry_run)).decode(), end="")


if __name__ == "__main__":
    main()
