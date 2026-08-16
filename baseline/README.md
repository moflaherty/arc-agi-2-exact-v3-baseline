# ARC Skill Engine Issue #1496 corrected private offline package

This is a frozen research-only package. It does not authorize Kaggle entry,
publication, upload, or submission.

Validate the package without reading a challenge:

```text
python -I -B run_candidate.py --validate-only
```

Run an already-authorized challenge into an existing empty work directory:

```text
python -I -B run_candidate.py --challenge /kaggle/input/.../arc-agi_test_challenges.json --work-directory /kaggle/working
```

The command writes `submission.json`, `metrics.json`, and an atomic
evidence-only `checkpoint.json` after each completed task. It requires Python
3.11 or newer and the standard library only. Internet access must remain
disabled. Static validation and Python audit hooks deny process, shell,
fork/spawn/exec, network, and unsafe native-FFI capabilities. The sole process
exception is the fixed parent-to-task-worker command shown by the package
manifest; task workers receive no process-launch exception.
