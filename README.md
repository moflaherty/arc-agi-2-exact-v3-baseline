# ARC-AGI-2 exact v3 baseline

This repository is the dedicated public release of the exact qualified v3
ARC Skill Engine baseline authorized by
[Issue #1500](https://github.com/moflaherty/arc-skill-engine/issues/1500).
The executable and corpus bytes are unchanged from qualification.

## Sealed identities

- package manifest SHA-256: `86389c0d009e585b989dac5df2196745a19491a1a827da8e25cd94edc64f8474`
- package archive SHA-256: `b389b31b613a4ce566ad72234b0f3c2eefcc72c8987c604f7522bedcfe444f4c`
- private qualification evidence-index SHA-256: `7f42288110ed623b3a379af584e2e231b44b108bbb42b3c4df0f65458614c88b`
- source repository commit: `b39329a3cf3a4dfd5d5de42543f391b29cb6ebdb`
- source repository tree: `f2930f1ee1ef38021165c5739661c468b7fe35b6`

`baseline/` is an exact copy of the qualified package. The release asset at
`artifacts/package-v3.zip` is the exact sealed archive. The notebook embeds
that same archive and verifies its digest before extracting it.

The sealed `baseline/README.md`, package manifest, and candidate records retain
their pre-publication qualification-state metadata byte-for-byte. References
there to publication being blocked or licensing being unresolved describe the
historical state in which those bytes were sealed. The operative release terms
and provenance closure are the root [LICENSE](LICENSE), [NOTICE](NOTICE), and
[ATTRIBUTION.md](ATTRIBUTION.md), authorized after the OWNER rights attestation.

## Scope and boundaries

Apache-2.0 is applied only to material Michael O'Flaherty controls. External
data and toolchain rights remain with their respective owners. ARC-AGI-2
lineage and its Apache-2.0 notice are preserved. ConceptARC was used only in a
separately governed research/training lane under MIT; no ConceptARC data is in
this release or in v3. No raw ARC-AGI-2/Kaggle competition task data, hidden
outputs, test solutions, credentials, model weights, or third-party packages
are distributed here.

The baseline requires Python 3.11 or newer and the standard library only. It
has no hosted model/API dependency and is intended to run with internet access
disabled. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) and run:

```text
python -I -B verify_release.py --dry-run
python -I -B baseline/run_candidate.py --validate-only
```

The prior authorized engineering replay reproduced 92/92 expected outputs
across 85/85 tasks in one run with zero retries. That is a qualification record,
not a Kaggle score, prize-eligibility statement, generalization result, winning
claim, or paper claim. No legal-compliance or prize-eligibility guarantee is
made. In particular, ARC Prize's current overview separately describes a
public-domain-style licensing condition for submitter-authored code; this
Apache-2.0 baseline makes no claim to satisfy that prize condition.
