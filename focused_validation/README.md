# Focused validation of the PFAS-count retest rule

This secondary round keeps the two UCMR 5 holdouts, monthly decision pools, and nominal 20% allocation. It compares the count to a deterministic history-first rule and separates missing follow-up by reason. `FOCUSED_PROTOCOL.md` records the decisions made before estimating the new contrasts. The EPA UCMR 3 archive is an input to the rule, and all evaluated follow-up comes from the original UCMR 5 holdouts.

## Results

| Holdout | Slots | Count detections | History-first detections | Count gain per 100 retests (paired 95% interval) |
| --- | ---: | ---: | ---: | --- |
| 2025 temporal | 759 | 24 | 13 | 1.45 (0.00 to 2.34) |
| Regions 2 and 10 | 436 | 26 | 10 | 3.67 (1.46 to 5.10) |

The history-first rule prioritized an earlier reported PFOA or PFOS detection from UCMR 3 at the same entry point and source type, then prioritized larger systems. Usable historical records matched 626 of 4,021 evaluable temporal entries and 773 of 2,385 geographic entries. Only two and seven had prior positives at the historical 20 ng/L PFOA and 40 ng/L PFOS reporting limits. The historical flag changed one temporal and four geographic selections compared with the size fallback, with the same detection totals. Withholding flags for decisions before the April 2024 standardized archive changed three geographic selections and yielded the same count of follow-up positives. The comparator chiefly reflects the size fallback and does not represent policies using newer, denser site histories or utility-specific operating knowledge.

### Missing follow-up

| Holdout | Out-of-window SE2 | Other unavailable or uninterpretable SE2 | Sharp count-minus-history bounds per 100 retests | Sharp count-minus-random bounds per 100 retests |
| --- | ---: | ---: | --- | --- |
| 2025 temporal | 304 | 100 | −3.13 to 6.01 | −5.33 to 8.39 |
| Regions 2 and 10 | 237 | 68 | −2.45 to 8.59 | −6.06 to 11.78 |

In the sensitivity below, all unknowns start at the cohort's observed eligible positivity of 1.49% or 2.89%. Positivity then rises only among count-unselected unknowns in the indicated group. Showing the absolute and excess rates makes the size of the scenario transparent. These values are hypothetical inputs. They do not estimate the positivity of the unobserved outcomes.

| Comparator | Holdout | Out-of-window only | Other unavailable only | Both groups |
| --- | --- | --- | --- | --- |
| History-first | 2025 temporal | 49.5% (+48.0 percentage points) | 93.8% (+92.3 points) | 33.1% (+31.6 points) |
| History-first | Regions 2 and 10 | 79.6% (+76.7 points) | Gain persists at 100% | 61.1% (+58.2 points) |
| Expected random | 2025 temporal | 30.5% (+29.0 points) | Gain persists at 100% | 24.1% (+22.6 points) |
| Expected random | Regions 2 and 10 | 40.3% (+37.4 points) | Gain persists at 100% | 32.4% (+29.6 points) |

Known count-unselected entries on the full rosters had 1.10% and 2.25% positivity, respectively. The stratified rates illustrate what a particular missingness pattern would require. The unrestricted bounds still permit a reversal. The earlier full-roster model-versus-count bounds remain −2.64 to 3.00 and −2.45 to 3.89. Sparse, high-threshold historical flags limit the scope of comparison with actual monitoring practice.

## Reproduce from a repository checkout

Use the Python environment from the root `requirements.txt`, Bash, `unzip`, and `curl`. Run these commands at the repository root. The script checks the exact historical ZIP digest alongside the earlier locked study inputs.

```sh
run_directory=$(mktemp -d)
for phase in 2 3 4; do
  unzip -q "frozen_archives/PFAS_UCMR5_Phase_${phase}.zip" -d "$run_directory/phase${phase}"
done
curl -fL 'https://www.epa.gov/system/files/other-files/2024-04/ucmr3-occurrence-data-by-method-classification.zip' -o "$run_directory/ucmr3.zip"
export PYTHONPATH="$run_directory/phase3:$run_directory/phase4:source"
python focused_validation/test_focused.py
python focused_validation/validate_history.py \
  --manifest "$run_directory/phase2/frozen/split_manifest.csv" \
  --replay "$run_directory/phase4/results/holdout_point_replay.csv" \
  --original "$run_directory/phase4/results/primary_and_geographic_results.json" \
  --original-bounds "$run_directory/phase4/results/missing_followup_bounds.json" \
  --secondary source/SECONDARY_RESULTS.json \
  --history "$run_directory/ucmr3.zip" \
  --protocol focused_validation/FOCUSED_PROTOCOL.md \
  --output "$run_directory/reproduced"
diff -r focused_validation/results "$run_directory/reproduced"
```

The raw historical archive is available from EPA. The matched results were deduplicated by entry point, water-source category, sample date, sample identifier, and analyte. No individual new utility records are required to interpret the published aggregate comparison. [EPA occurrence archive](https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule#3) · [EPA documentation of historical record availability](https://echo.epa.gov/system/files/PFAS_Analytic_Tools_Metadata_2022-12-28_508.pdf)
