import itertools
import unittest

import numpy as np

from evaluate_count_vs_random import bootstrap, contrast, full_roster_bounds


def example_rows():
    return [{'pws_id': f'utility-{index // 2}', 'epa_region': '1', 'source_water': 'GW',
             'decision_date': '2025-01-31', 'count_score': str(10 - index),
             'tie_break_sha256': str(index)} for index in range(10)]


class SecondaryContrastTests(unittest.TestCase):
    def test_bounds_equal_extremes_over_every_completion(self):
        rows = example_rows()
        known = np.array([1, -1, -1, 0, 0, -1, 0, 0, 0, 0])
        values = []
        for completed in itertools.product((0, 1), repeat=3):
            labels = known.copy()
            labels[labels < 0] = completed
            slots, count, expected = contrast(rows, labels, 20)
            values.append(100 * (count - expected) / slots)
        bounds = full_roster_bounds(rows, known, 20)
        self.assertAlmostEqual(bounds['lower_per_100'], min(values))
        self.assertAlmostEqual(bounds['upper_per_100'], max(values))
        self.assertEqual(bounds['unknown_selected'], 1)
        self.assertEqual(bounds['unknown_other'], 2)

    def test_bootstrap_exactly_zero_when_every_result_is_positive(self):
        result = bootstrap(example_rows(), np.ones(10, dtype=int), 20, 40, 42)
        self.assertEqual(result['draws_with_slots'], 40)
        self.assertAlmostEqual(result['lower_95'], 0)
        self.assertAlmostEqual(result['upper_95'], 0)

    def test_no_followup_missing_collapses_bounds_to_contrast(self):
        rows = example_rows()
        labels = np.array([1, 0, 1, 0, 0, 1, 0, 0, 0, 0])
        slots, count, expected = contrast(rows, labels, 20)
        bounds = full_roster_bounds(rows, labels, 20)
        self.assertAlmostEqual(bounds['lower_per_100'], 100 * (count - expected) / slots)
        self.assertEqual(bounds['lower_per_100'], bounds['upper_per_100'])


if __name__ == '__main__':
    unittest.main()
