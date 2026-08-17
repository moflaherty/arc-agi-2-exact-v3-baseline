# ARC-AGI-2 frozen v0.8 offline baseline

This append-only public source package is the exact frozen v0.8 baseline
authorized by [Issue #1515](https://github.com/moflaherty/arc-skill-engine/issues/1515),
OWNER comment `5315735318`, `OPTION_1`. It does not replace or alter the prior
exact-v3 release or its `v3.0.0` tag.

## Exact identities

- package ID: `issue-1515-frozen-v0.8-offline-kaggle-baseline-v1`
- governed source commit: `1fc2ee3c9e7e0d008c76551f359f6c2fcb15ceec`
- governed source tree: `07e2ab0a5975f27a43aff76e01efcb686ea6386f`
- engine manifest identity:
  `7f204b77738bb891d819f4be97ee637f14b27ec046cfc9959b065029ba32f285`
- package manifest SHA-256:
  `23acd28e1f76b7b845eab256a3b56f0c46ab7dd8568912b1b88d3db9c2f66b18`
- package membership-tree SHA-256:
  `5cf4185b72b762cc52e87cfa0e46a6bc60898343b21b2ead31a5c4bfc1bf27bb`
- package archive SHA-256:
  `7677c968126d85d0f5f2f1025d31b60e0aba1be5ab8b5c50e999c889eb53796a`
- notebook SHA-256:
  `e02c3e066ab21108291c658022812ae703686c4b2a62ccce87eb4039391d500d`

`package/` contains the complete standard-library-only executable source
closure and exact corpus members. `frozen-v0.8-package-v1.zip` is the same
source closure as a deterministic archive. The notebook embeds and verifies
that archive before running it.

## Offline execution

Validate the package with Python 3.11 or newer:

```text
python -I -B package/run_candidate.py --validate-only
```

To execute it, provide an authorized ARC challenge and an existing empty work
directory outside `package/`:

```text
python -I -B package/run_candidate.py \
  --challenge /path/to/arc-agi_test_challenges.json \
  --work-directory /path/to/empty-output-directory
```

The runner fails closed unless every test input has exactly two distinct
attempts. It has no third-party runtime package, hosted model/API dependency,
or internet-dependent execution path. Runtime audit hooks block network,
process-spawn, and ctypes events. The package contains some transitively
required historical source modules with dormant process/server/environment
helpers; none is invoked by the frozen solve path, and a blocked capability
event terminates execution.

## Qualification and scope

The exact package reproduced the immutable projection trace across all 1,000
official public-training tasks: attempt 1 `208/1000`, two-attempt oracle
`209/1000`, and scientific training-fit `210/1000`. These are package
equivalence and public-training observations, not public leaderboard results.
No public-evaluation boundary was reopened and no public-evaluation output was
accessed for qualification.

No solver, candidate membership, vocabulary, corpus, primitive, strategy,
rank/count policy, lifecycle, or score definition changed. No eligibility,
winning, universality, scientific-success, generalization, legal-compliance,
or paper claim is made.

Apache-2.0 applies only to material Michael O'Flaherty controls. ARC-AGI-2
lineage and its Apache-2.0 attribution are preserved inside the package. No raw
competition task data, expected output, hidden output, private/final score,
credential, model weight, or third-party package is distributed here.
