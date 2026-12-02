"""Regression checks for scoped source dates and retained future-date rejection."""
from datetime import date
import unittest
from validate import source_check_date


class ScopedSourceDates(unittest.TestCase):
    def test_scoped_committee_review_can_postdate_broad_snapshot(self):
        broad_snapshot = date(2026, 11, 8)
        observed = source_check_date('2026-12-02', date(2026, 12, 2), 'new-committee')
        self.assertGreater(observed, broad_snapshot)
        self.assertEqual(broad_snapshot, date(2026, 11, 8))

    def test_future_observations_are_rejected_for_both_record_classes(self):
        for label in ('committee-469', 'participation-call'):
            with self.subTest(label=label), self.assertRaisesRegex(AssertionError, 'future source check'):
                source_check_date('2026-12-03', date(2026, 12, 2), label)

    def test_invalid_calendar_date_is_rejected(self):
        with self.assertRaises(ValueError):
            source_check_date('2026-02-30', date(2026, 12, 2), 'committee')


if __name__ == '__main__':
    unittest.main()
