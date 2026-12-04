#!/usr/bin/env bash
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$repo_dir"
replay_dir=$(mktemp -d)
trap 'rm -rf -- "$replay_dir"' EXIT
for phase in 1 2 3 4; do
  unzip -q "frozen_archives/PFAS_UCMR5_Phase_${phase}.zip" -d "$replay_dir/phase${phase}"
  (cd "$replay_dir/phase${phase}" && sha256sum -c --quiet SHA256SUMS)
done
export PYTHONPATH="$replay_dir/phase4:$replay_dir/phase3"
python source/test_secondary.py
python source/evaluate_count_vs_random.py \
  --manifest "$replay_dir/phase2/frozen/split_manifest.csv" \
  --replay "$replay_dir/phase4/results/holdout_point_replay.csv" \
  --prior-results "$replay_dir/phase4/results/primary_and_geographic_results.json" \
  --output "$replay_dir/secondary.json"
diff source/SECONDARY_RESULTS.json "$replay_dir/secondary.json"
mkdir -p regenerated/figures
python source/make_assets.py \
  --phase1-summary "$replay_dir/phase1/cohort/summary.json" \
  --phase4-results "$replay_dir/phase4/results" \
  --secondary-results "$replay_dir/secondary.json" \
  --output regenerated
python source/plot_gain.py \
  --prior-results "$replay_dir/phase4/results/primary_and_geographic_results.json" \
  --prior-bounds "$replay_dir/phase4/results/missing_followup_bounds.json" \
  --secondary-results "$replay_dir/secondary.json" \
  --output regenerated/figures/Figure_3_Policy_Contrasts
for saved_table in outputs/tables/*.csv; do
  diff "$saved_table" "regenerated/tables/$(basename -- "$saved_table")"
done
