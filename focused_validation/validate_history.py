"""Replay historical priority and quantify follow-up sensitivity on locked holdouts."""
import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from evaluate_count_vs_random import BUDGET, DRAWS, SEED, load_rows
from phase4_metrics import COUNT, PRIMARY, cluster_bootstrap, full_roster_bounds, pool_indices, rank_indices


INPUTS = {
    'manifest': 'fbcc20b61f559f0ac008c15d73bb3659f1d166d65022b8d82887bad591f46bac',
    'replay': 'b70127c70d7337e70bbb78ecefd92aa414f20dd995afc33512e5a95bc731707d',
    'original': '77579b7c262f7a736bd797d28c0e3bd6065c874eba6de0340980a5fbeb0a5b00',
    'original_bounds': '31b35601ed1e4f0a4c446c3394581942a22c5f9cb37ff4d928d787bd3396e3b9',
    'secondary': '5a934a415162f1d904c9cbef4599b7a08a2eb596ee5940d2fc61d10c6a0993c8',
    'history': '477e62795cb8d1ef1950dcea73f6bc067edb5dc47dbeb2db5443e46e4ffdf14b',
    'protocol': 'e405ea7f22215c8eb6ba082ef4460e7afca63f2c774c8061c9e3ba1baabcc257',
}
HISTORICAL_SOURCE = 'https://www.epa.gov/system/files/other-files/2024-04/ucmr3-occurrence-data-by-method-classification.zip'
DOCUMENTED_PUBLIC = date(2022, 12, 28)
VINTAGE_MONTH_END = date(2024, 4, 30)
MRL = {'PFOA': Decimal('.02'), 'PFOS': Decimal('.04')}
REASONS = ('outside_window', 'other_uninterpretable')
HISTORY = 'historical_priority'
RANDOM = 'uniform_random'


def identifier(values):
    return tuple(value.strip().upper() for value in values)


def history_by_entry_point(archive):
    analytical = defaultdict(set)
    point_sources = defaultdict(set)
    dates = set()
    audit = Counter()
    with ZipFile(archive) as zipped, zipped.open('UCMR3_537.txt') as data:
        table = csv.DictReader(io.TextIOWrapper(data, encoding='latin-1'), delimiter='\t')
        for row in table:
            analyte = row['Contaminant'].strip().upper()
            if analyte not in MRL or row['SamplePointType'].strip().upper() != 'EP':
                continue
            audit['entry_point_target_rows'] += 1
            key = identifier(row[field] for field in ('PWSID', 'FacilityID', 'SamplePointID'))
            source = row['FacilityWaterType'].strip().upper()
            if not all(key) or not source:
                raise ValueError('Incomplete UCMR 3 identifier')
            if Decimal(row['MRL']) != MRL[analyte] or row['Units'].strip() != 'µg/L' or row['MethodID'] != 'EPA 537':
                raise ValueError('Unexpected UCMR 3 target threshold, unit, or method')
            collected = datetime.strptime(row['CollectionDate'], '%m/%d/%Y').date()
            dates.add(collected)
            point_sources[key].add(source)
            sign = row['AnalyticalResultsSign'].strip()
            value = row['AnalyticalResultValue'].strip()
            if sign == '=' and value and Decimal(value) >= MRL[analyte]:
                detected = True
            elif sign == '<' and not value:
                detected = False
            else:
                raise ValueError('Inconsistent UCMR 3 reporting sign or value')
            analytical[key, source, collected, row['SampleID'], analyte].add(detected)
    by_entry = defaultdict(list)
    for (key, source, collected, _, _), flags in analytical.items():
        if len(flags) > 1:
            audit['conflicting_assay_groups_omitted'] += 1
            continue
        by_entry[key, source].append((collected, next(iter(flags))))
    audit['assay_groups'] = len(analytical)
    audit['exact_entry_points'] = len(point_sources)
    audit['historical_positive_assay_groups'] = sum(flag for rows in by_entry.values() for _, flag in rows)
    return by_entry, point_sources, {**audit, 'earliest_collection': min(dates).isoformat(),
                                     'latest_collection': max(dates).isoformat()}


def mark_history(rows, history, point_sources):
    for row in rows:
        key = identifier(row['entry_point_id'].split('|'))
        decision = date.fromisoformat(row['decision_date'])
        first = date.fromisoformat(row['se1_date'])
        records = [detection for collected, detection in history.get((key, row['source_water']), [])
                   if collected < first and DOCUMENTED_PUBLIC < decision]
        row['exact_history_match'] = key in point_sources
        row['usable_source_matched_history'] = bool(records)
        row['prior_positive'] = any(records)
        row['positive_after_version_screen'] = row['prior_positive'] and decision >= VINTAGE_MONTH_END


def selected(rows, scores):
    return {i for pool in pool_indices(rows)
            for i in rank_indices(pool, rows, scores)[:len(pool) * BUDGET // 100]}


def missing_reason(row):
    return 'outside_window' if row['evaluation_status'] == 'se2_outside_study_window' else 'other_uninterpretable'


def uncertainty(rows, count_pick, comparison_weights, labels):
    """Exact binary bounds and rate-based tipping for the full roster."""
    slots = len(count_pick)
    difference = [int(i in count_pick) - weight for i, weight in enumerate(comparison_weights)]
    known = sum(weight for weight, status in zip(difference, labels) if status == 1)
    unknown = [i for i, status in enumerate(labels) if status < 0]
    lower = known + sum(min(difference[i], 0) for i in unknown)
    upper = known + sum(max(difference[i], 0) for i in unknown)
    cohort_positivity = Fraction(sum(status == 1 for status in labels), sum(status >= 0 for status in labels))
    known_not_selected = [status for i, status in enumerate(labels) if status >= 0 and i not in count_pick]
    baseline = known + cohort_positivity * sum(difference[i] for i in unknown)
    groups = {}
    for name in (*REASONS, 'both_reasons'):
        members = [i for i in unknown if name == 'both_reasons' or missing_reason(rows[i]) == name]
        outside_count = [i for i in members if i not in count_pick]
        slope = -sum(difference[i] for i in outside_count)
        extra = baseline / slope if slope and baseline > 0 else None
        max_positivity = 1 - cohort_positivity
        feasible = extra is not None and extra <= max_positivity
        if baseline <= 0:
            status = 'no_positive_gain_at_common_rate'
        elif feasible:
            status = 'tipping_within_0_to_100_percent'
        else:
            status = 'gain_persists_up_to_100_percent'
        groups[name] = {
            'unknown_total': len(members), 'unknown_count_selected': len(members) - len(outside_count),
            'unknown_count_unselected': len(outside_count),
            'count_unselected_comparator_weight': float(slope),
            'tipping_status': status, 'extra_positivity_points': float(100 * extra) if feasible else None,
            'tipping_unselected_positivity_percent': float(100 * (cohort_positivity + extra)) if feasible else None,
            'gain_per_100_if_target_group_unselected_all_positive': float(100 * (baseline - max_positivity * slope) / slots),
        }
    return {'full_roster_slots': slots, 'known_hit_difference': float(known),
            'sharp_lower_per_100': float(100 * lower / slots), 'sharp_upper_per_100': float(100 * upper / slots),
            'common_rate_percent': float(100 * cohort_positivity),
            'observed_count_unselected_positivity_percent': 100 * sum(known_not_selected) / len(known_not_selected),
            'gain_per_100_at_common_rate': float(100 * baseline / slots), 'missing_groups': groups}


def analyze(rows, reference, sharp_reference, random_reference):
    labels = [int(r['evaluable_outcome_at_least_4']) if r['evaluation_status'] == 'evaluable' else -1 for r in rows]
    evaluable = [r for r, status in zip(rows, labels) if status >= 0]
    observed = np.array([status for status in labels if status >= 0], dtype=int)
    count = [float(r['count_score']) for r in evaluable]
    size = [int(r['system_size'] == 'L') for r in evaluable]
    history = [2 * r['prior_positive'] + large for r, large in zip(evaluable, size)]
    strict_vintage = [2 * r['positive_after_version_screen'] + large for r, large in zip(evaluable, size)]
    count_pick, history_pick, fallback_pick, vintage_pick = (selected(evaluable, s) for s in (count, history, size, strict_vintage))
    if count_pick != {i for i, r in enumerate(evaluable) if r['count_selected'] == '1'}:
        raise ValueError('Reproduced count-rule selections differ from the locked replay')
    slots = len(count_pick)
    count_hits = int(observed[sorted(count_pick)].sum())
    history_hits = int(observed[sorted(history_pick)].sum())
    assert (slots, count_hits, len(observed), int(observed.sum())) == (
        reference['retest_slots'], reference['policies']['count']['hits'],
        reference['evaluable_entry_points'], reference['positive_entry_points'])
    assert abs(100 * (count_hits - reference['random_expected_hits']) / slots - random_reference['gain_per_100']) < 1e-12
    # The frozen helper returns its second policy minus its first. Here those inputs are the count and historical rule.
    interval = cluster_bootstrap(evaluable, observed, {COUNT: history, PRIMARY: count}, BUDGET, DRAWS, SEED)
    count_full = [float(r['count_score']) for r in rows]
    history_full = [2 * r['prior_positive'] + int(r['system_size'] == 'L') for r in rows]
    full_pick = selected(rows, count_full)
    history_full_pick = selected(rows, history_full)
    default_weights = [Fraction(0)] * len(rows)
    for pool in pool_indices(rows):
        chance = Fraction(len(pool) * BUDGET // 100, len(pool))
        for i in pool:
            default_weights[i] = chance
    random = uncertainty(rows, full_pick, default_weights, labels)
    historical = uncertainty(rows, full_pick, [Fraction(i in history_full_pick) for i in range(len(rows))], labels)
    prior_random_bounds = random_reference['full_roster']
    for side in ('lower', 'upper'):
        assert abs(random[f'sharp_{side}_per_100'] - prior_random_bounds[f'{side}_per_100']) < 1e-12
    model_s = [float(r['hierarchical_logistic_score']) for r in rows]
    original_model_bounds = full_roster_bounds(rows, np.array(labels), {COUNT: count_full, PRIMARY: model_s}, BUDGET)
    assert original_model_bounds == sharp_reference
    return {
        'historical_cover': {field: {scope: sum(r[field] for r in values)
                                    for scope, values in (('full_roster', rows), ('evaluable', evaluable))}
                             for field in ('exact_history_match','usable_source_matched_history','prior_positive',
                                           'positive_after_version_screen')},
        'observed_comparison': {
            'actionable_entries': len(rows), 'evaluable_entries': len(evaluable), 'evaluable_positives': int(observed.sum()),
            'slots_per_policy': slots, 'count_hits': count_hits, 'history_priority_hits': history_hits,
            'expected_random_hits': reference['random_expected_hits'], 'count_minus_history_extra_per_100': 100 * (count_hits - history_hits) / slots,
            'paired_95_interval': interval, 'shared_slots': len(count_pick & history_pick),
            'history_selected_flagged_entries': sum(evaluable[i]['prior_positive'] for i in history_pick),
            'history_added_slots_over_size_fallback': len(history_pick - fallback_pick),
            'history_prioritization_changed_hit_count_vs_size_fallback': history_hits - int(observed[sorted(fallback_pick)].sum()),
            'vintage_screen_history_hits': int(observed[sorted(vintage_pick)].sum()),
            'vintage_screen_changed_slots': len(vintage_pick - history_pick),
        },
        'full_roster': {HISTORY: historical, RANDOM: random, 'original_model_bounds': original_model_bounds},
    }


def write_tables(output, results):
    rows = []
    comparisons = []
    for cohort, data in results.items():
        observed = dict(data['observed_comparison'])
        interval = observed.pop('paired_95_interval')
        cover = data['historical_cover']
        historical = data['full_roster'][HISTORY]
        comparisons.append({'cohort': cohort, **observed, 'lower_95': interval['lower_95'],
                            'upper_95': interval['upper_95'],
                            'matched_history_evaluable': cover['usable_source_matched_history']['evaluable'],
                            'prior_positive_evaluable': cover['prior_positive']['evaluable'],
                            'full_roster_lower_per_100': historical['sharp_lower_per_100'],
                            'full_roster_upper_per_100': historical['sharp_upper_per_100']})
        for comparator in (HISTORY, RANDOM):
            estimate = data['full_roster'][comparator]
            for group, missing in estimate['missing_groups'].items():
                rows.append({'cohort': cohort, 'comparator': comparator, 'missing_followup_group': group,
                             'common_positivity_percent': estimate['common_rate_percent'],
                             'observed_count_unselected_positivity_percent': estimate['observed_count_unselected_positivity_percent'],
                             'gain_per_100_at_common_rate': estimate['gain_per_100_at_common_rate'], **missing})
    exports = {'Historical_Priority_Comparison.csv': comparisons, 'Missing_Followup_Tipping.csv': rows}
    for filename, records in exports.items():
        with (output / filename).open('w', newline='') as f:
            writer = csv.DictWriter(f, list(records[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*INPUTS, 'output'):
        parser.add_argument('--' + name.replace('_', '-'), required=True, type=Path)
    args = parser.parse_args()
    for name, digest in INPUTS.items():
        if sha256(getattr(args, name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'{name} does not match the frozen input digest')
    rosters = load_rows(args.manifest, args.replay)
    history, point_sources, audit = history_by_entry_point(args.history)
    original = json.loads(args.original.read_text())
    bounds = json.loads(args.original_bounds.read_text())
    secondary = json.loads(args.secondary.read_text())['cohorts']
    results = {}
    for cohort, rows in sorted(rosters.items()):
        mark_history(rows, history, point_sources)
        results[cohort] = analyze(rows, original[cohort], bounds[cohort], secondary[cohort])
    payload = {'inputs_sha256': INPUTS, 'history_source': HISTORICAL_SOURCE, 'ucmr3_archive_audit': audit,
               'nominal_budget_percent': BUDGET, 'cohorts': results}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'Focused_Validation_Results.json').write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n')
    write_tables(args.output, results)


if __name__ == '__main__':
    main()
