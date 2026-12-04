import itertools
import unittest
from fractions import Fraction

from validate_history import uncertainty


class MissingFollowupTests(unittest.TestCase):
    def setUp(self):
        self.labels = [1, -1, 0, -1, -1, 0, 0, 0]
        self.rows = [{'evaluation_status': 'se2_outside_study_window' if i in (1, 4) else 'missing_se2'}
                     for i in range(len(self.labels))]
        self.count = {0, 3}

    def test_group_tipping_and_sharp_bounds(self):
        comparator = {1, 4}
        result = uncertainty(self.rows, self.count, [Fraction(i in comparator) for i in range(8)], self.labels)
        group = result['missing_groups']['outside_window']
        self.assertAlmostEqual(result['common_rate_percent'], 20)
        self.assertAlmostEqual(group['extra_positivity_points'], 40)
        self.assertAlmostEqual(group['tipping_unselected_positivity_percent'], 60)
        self.assertAlmostEqual(result['sharp_lower_per_100'], -50)
        self.assertAlmostEqual(result['sharp_upper_per_100'], 100)
        other = result['missing_groups']['other_uninterpretable']
        self.assertEqual(other['tipping_status'], 'gain_persists_up_to_100_percent')

    def test_uniform_random_bounds_match_exhaustive_completions(self):
        chances = [Fraction(1, 4)] * len(self.labels)
        result = uncertainty(self.rows, self.count, chances, self.labels)
        possible = []
        for values in itertools.product((0, 1), repeat=3):
            completed = self.labels.copy()
            for i, value in zip((1, 3, 4), values):
                completed[i] = value
            possible.append(50 * (sum(completed[i] for i in self.count) - sum(completed) / 4))
        self.assertAlmostEqual(result['sharp_lower_per_100'], min(possible))
        self.assertAlmostEqual(result['sharp_upper_per_100'], max(possible))


if __name__ == '__main__':
    unittest.main()
