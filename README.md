# PFOA and PFOS retest prioritization in UCMR 5

This repository accompanies the research manuscript *Prioritizing drinking-water retests for PFOA and PFOS after an initial nondetect*. It documents a retrospective analysis of fixed-capacity repeat testing at U.S. public drinking-water entry points.

The primary comparison is a hierarchical logistic score versus the count of other first-visit PFAS detected. In the 2025 holdout with evaluable follow-up, the two policies recovered 21 and 24 positives in 759 retests. The count rule recovered about 2.2 times the expected uniform-random yield at the same capacity. In the withheld-region cohort it recovered 26 positives in 436 slots compared with 12.52 expected random detections. Both holdouts are from UCMR 5. Full-roster bounds allow a reversal of the estimated count-rule advantage when follow-up is unknown.

## Contents

- `frozen_archives/` preserves the five verified stages of cohort derivation, validation design, model fitting, held-out evaluation, and state metadata qualification. Each ZIP includes its own code, documentation, and SHA-256 manifest.
- `source/` contains the post-holdout count-versus-random analysis, tests, pre-computation addendum, plot and table code, and its locked result.
- `outputs/` contains the scientific figures, graphical abstract, and source tables used in the study.
- `SHA256SUMS` records file integrity for the deposit.

## Focused validation

The [focused round](focused_validation/README.md) compares the count rule with a history-first, system-size rule using documented UCMR 3 records. It also reports missing-follow-up tipping rates separately by reason. The original results and reproduction commands remain available below.

## Rebuild paper outputs

On a system with Python 3.11 or later, `unzip`, and `sha256sum`, start from a checkout of this repository.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
sha256sum -c SHA256SUMS
bash rebuild_outputs.sh
```

The script verifies the frozen inputs, runs the secondary unit tests, reproduces the secondary estimate and CSV tables, and writes the regenerated figures and tables under `regenerated/`. PDFs and Excel files can contain tool-generated timestamps. To rebuild upstream cohort selection, development, and evaluation, extract the original phase archives and follow the README or phase report in each. Fetch the official occurrence ZIP and compare its digest with the archived value before ingestion. The live EPA ZIP may change.

Pinned EPA occurrence ZIP SHA-256 is `313c88a247ab41c7e0c5da9487241a96f1cb03418c79db50261d6e4e74158f2a`. The raw archive and state laboratory downloads are obtained from their source agencies. [EPA occurrence downloads](https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule)
