# Reproducibility

## Verify the release

Use Python 3.11 or newer with no third-party packages:

```text
python -I -B verify_release.py
python -I -B verify_release.py --dry-run
```

The verifier checks every public file covered by `RELEASE-MANIFEST.json`, the
exact package manifest and its 155 members, the `b389b31b613a4ce566ad72234b0f3c2eefcc72c8987c604f7522bedcfe444f4c` archive
digest and all 156 archive members, the Apache-2.0 license identity, notebook
metadata, the embedded archive, and package import/validation. `--dry-run`
also executes the notebook code against a synthetic one-task challenge without
network access or any competition output.

## Run the baseline

First validate the immutable package:

```text
python -I -B baseline/run_candidate.py --validate-only
```

To run it, provide an authorized ARC challenge JSON and an existing empty work
directory. Do not place the challenge or work directory inside `baseline/`.

```text
python -I -B baseline/run_candidate.py \
  --challenge /path/to/arc-agi_test_challenges.json \
  --work-directory /path/to/empty-output-directory
```

The runner writes `submission.json`, `metrics.json`, and `checkpoint.json`.
The submission maps every challenge task to one row per test input, and each
row contains exactly `attempt_1` and `attempt_2` grids.

## Kaggle notebook

`kaggle/arc-agi-2-exact-v3-baseline.ipynb` contains the exact sealed archive,
verifies it before extraction, discovers the competition challenge by filename,
runs offline, validates task/test cardinalities and grid bounds, and writes
`/kaggle/working/submission.json`. Its metadata disables internet and attaches
only the `arc-prize-2026-arc-agi-2` competition source. It does not read a solution file
or inspect hidden outputs.
