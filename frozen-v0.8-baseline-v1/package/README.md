# Frozen v0.8 offline Kaggle baseline

This package is the byte-sealed Issue #1515 projection of the v0.8 count-budget
engine already present on governed `main` at
`1fc2ee3c9e7e0d008c76551f359f6c2fcb15ceec`.

It is deliberately narrow:

- standard-library Python only;
- no network, hosted API, model, credential, or secret dependency;
- the unchanged v0.8 candidate membership, executable bindings, ranking,
  count budgets, score definitions, and distinct two-attempt policy;
- the governed candidate-v0.7 records and task-id keyed baseline preferences
  used by the frozen engine; unknown task IDs receive the frozen null preference;
- exactly two output grids for every supplied test input or a fail-closed exit.

Run from an extracted package:

```text
python -I -B run_candidate.py --challenge /path/to/arc-agi_test_challenges.json --work-directory /empty/output/directory
```

The only prediction artifact is `submission.json`. `run-metrics.json` contains
aggregate resource and deterministic identity information, never input grids,
prediction grids, expected outputs, per-task traces, or secrets.

This is a baseline artifact, not an eligibility, winning, universality,
scientific-success, or generalization claim. Included candidate records retain
their existing proposal/candidate lifecycle states. No primitive, macro,
strategy, corpus program, or lifecycle state is advanced by this package.

Project-authored material is published under Apache-2.0 pursuant to the durable
Issue #1491/#1500 license decision. ARC-AGI-2 data is Apache-2.0 and is not
redistributed in this package. Python is used under the PSF license.

