"""Estimate the secondary count-rule contrast from the locked Phase 4 replay."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np

from phase4_metrics import pool_indices, rank_indices, ranked_discoveries


BUDGET = 20
DRAWS = 2000
SEED = 20261204
INPUT_DIGESTS = {
    'manifest': 'fbcc20b61f559f0ac008c15d73bb3659f1d166d65022b8d82887bad591f46bac',
    'replay': 'b70127c70d7337e70bbb78ecefd92aa414f20dd995afc33512e5a95bc731707d',
    'prior_results': '77579b7c262f7a736bd797d28c0e3bd6065c874eba6de0340980a5fbeb0a5b00',
}


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as input_file:
        return list(csv.DictReader(input_file))


def load_rows(manifest_path, replay_path):
    manifest = {row['entry_point_id']: row for row in read_csv(manifest_path)}
    rows = defaultdict(list)
    seen = set()
    for row in read_csv(replay_path):
        key = row['entry_point_id']
        original = manifest[key]
        fields = ('pws_id', 'epa_region', 'source_water', 'decision_date', 'se1_date')
        if key in seen or any(row[field] != original[field] for field in fields):
            raise ValueError(f'Duplicate or inconsistent replay record: {key}')
        if row['cohort'] != original['split_role'] or original['actionable_by_nominal_schedule'] != '1':
            raise ValueError(f'Invalid replay membership: {key}')
        seen.add(key)
        row['tie_break_sha256'] = original['tie_break_sha256']
        rows[row['cohort']].append(row)
    expected = {key for key, row in manifest.items() if row['split_role'] in rows
                and row['actionable_by_nominal_schedule'] == '1'}
    if seen != expected:
        raise ValueError('Replay does not cover the full actionable holdout rosters')
    return rows


def rank_pools(rows, percent):
    scores = [float(row['count_score']) for row in rows]
    for indices in pool_indices(rows):
        ranked = rank_indices(indices, rows, scores)
        yield ranked, len(ranked) * percent // 100


def contrast(rows, labels, percent, check_replay=False):
    count_hits, total_slots = 0, 0
    expected = Fraction(0)
    for ranked, slots in rank_pools(rows, percent):
        total_slots += slots
        count_hits += sum(int(labels[i]) for i in ranked[:slots])
        expected += Fraction(slots * sum(int(labels[i]) for i in ranked), len(ranked))
        if check_replay:
            selected = {i for i in ranked if rows[i]['count_selected'] == '1'}
            if selected != set(ranked[:slots]):
                raise ValueError('Recomputed count selections differ from locked replay')
    return total_slots, count_hits, float(expected)


def bootstrap(rows, labels, percent, draws, seed):
    by_region = defaultdict(set)
    for row in rows:
        by_region[int(row['epa_region'])].add(row['pws_id'])
    rng = np.random.default_rng(seed)
    cluster_index = {}
    regional_weights = []
    for region, utilities in sorted(by_region.items()):
        begin = len(cluster_index)
        cluster_index.update({(region, utility): begin + i for i, utility in enumerate(sorted(utilities))})
        n_utilities = len(utilities)
        regional_weights.append(rng.multinomial(n_utilities, np.full(n_utilities, 1 / n_utilities), size=draws))
    cluster_weights = np.concatenate(regional_weights, axis=1)
    row_cluster = np.array([cluster_index[int(row['epa_region']), row['pws_id']] for row in rows])
    total_slots = np.zeros(draws, dtype=int)
    count_hits = np.zeros(draws, dtype=int)
    random_hits = np.zeros(draws)
    for ranked, _ in rank_pools(rows, percent):
        weights = cluster_weights[:, row_cluster[ranked]]
        pool_size = weights.sum(axis=1)
        slots = pool_size * percent // 100
        total_slots += slots
        pool_labels = labels[ranked]
        count_hits += ranked_discoveries(weights, pool_labels, slots)
        random_hits += np.divide(slots * (weights @ pool_labels), pool_size,
                                 out=np.zeros(draws), where=pool_size > 0)
    usable = total_slots > 0
    gain = 100 * (count_hits[usable] - random_hits[usable]) / total_slots[usable]
    lower, upper = np.quantile(gain, [0.025, 0.975])
    return {'lower_95': float(lower), 'upper_95': float(upper),
            'draws_with_slots': int(usable.sum()), 'requested_draws': draws, 'seed': seed}


def full_roster_bounds(rows, labels, percent):
    known = Fraction(0)
    selected_missing, other_missing = [], []
    total_slots = 0
    known_selected_hits = 0
    for ranked, slots in rank_pools(rows, percent):
        total_slots += slots
        probability = Fraction(slots, len(ranked))
        for rank, i in enumerate(ranked):
            selected = rank < slots
            weight = int(selected) - probability
            if labels[i] < 0:
                (selected_missing if selected else other_missing).append(weight)
            elif labels[i] == 1:
                known += weight
                known_selected_hits += int(selected)
    lower, upper = known + sum(other_missing), known + sum(selected_missing)
    remaining = known
    tipping_count = 0 if remaining <= 0 else None
    if tipping_count is None:
        for n, weight in enumerate(sorted(other_missing), start=1):
            remaining += weight
            if remaining <= 0:
                tipping_count = n
                break
    return {'actionable_entries': len(rows), 'slots': total_slots,
            'unknown_selected': len(selected_missing), 'unknown_other': len(other_missing),
            'known_count_hits': known_selected_hits,
            'known_count_minus_expected_random_hits': float(known),
            'lower_per_100': float(100 * lower / total_slots),
            'upper_per_100': float(100 * upper / total_slots),
            'min_unselected_unknown_positives_to_erase_gain_if_no_selected_unknown_positives': tipping_count}


def cohort_result(rows, previous):
    labels = np.array([int(row['evaluable_outcome_at_least_4']) if row['evaluation_status'] == 'evaluable'
                       else -1 for row in rows], dtype=np.int64)
    evaluable_rows = [row for row, label in zip(rows, labels) if label >= 0]
    observed = labels[labels >= 0]
    slots, hits, expected = contrast(evaluable_rows, observed, BUDGET, check_replay=True)
    if (slots, hits, len(observed), int(observed.sum())) != (
        previous['retest_slots'], previous['policies']['count']['hits'],
        previous['evaluable_entry_points'], previous['positive_entry_points']
    ) or not np.isclose(expected, previous['random_expected_hits'], rtol=0, atol=1e-12):
        raise ValueError('Secondary point calculations do not reproduce the Phase 4 totals')
    return {
        'evaluable_entries': len(observed), 'observed_positives': int(observed.sum()), 'slots': slots,
        'count_hits': hits, 'random_expected_hits': expected,
        'count_yield_per_100': 100 * hits / slots, 'random_yield_per_100': 100 * expected / slots,
        'gain_per_100': 100 * (hits - expected) / slots, 'count_to_random_yield_ratio': hits / expected,
        'interval': bootstrap(evaluable_rows, observed, BUDGET, DRAWS, SEED),
        'full_roster': full_roster_bounds(rows, labels, BUDGET),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in INPUT_DIGESTS:
        parser.add_argument(f'--{name.replace("_", "-")}', type=Path, required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    for name, expected in INPUT_DIGESTS.items():
        if hashlib.sha256(getattr(args, name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'{name} does not match the pinned input digest')
    rows = load_rows(args.manifest, args.replay)
    previous = json.loads(args.prior_results.read_text())
    results = {name: cohort_result(entries, previous[name]) for name, entries in sorted(rows.items())}
    payload = {'nominal_budget_percent': BUDGET, 'sha256_inputs': INPUT_DIGESTS, 'cohorts': results}
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
