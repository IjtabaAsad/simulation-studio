"""Regression checks for repeated one-batch restocks."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studio.economy.shortages import longest_misses, purchase_history


class ShortageTests(unittest.TestCase):
    def test_priority_continues_across_restocks(self):
        self.assertEqual(purchase_history(42, 3), ("A", "A", "B"))
        self.assertEqual(purchase_history(1000, 3), ("B", "B", "A"))
        self.assertEqual(purchase_history(42), purchase_history(42, 11)[:10])

    def test_success_resets_the_streak_and_last_round_counts(self):
        buyers = tuple("AABAAABBBB")
        self.assertEqual(longest_misses(buyers, "A"), 4)
        self.assertEqual(longest_misses(buyers, "B"), 3)
        self.assertEqual(longest_misses(("A",), "A"), 0)

    def test_one_player_can_miss_all_ten_rounds(self):
        for seed, actor in ((1072963569, "A"), (4270335524, "B")):
            self.assertEqual(longest_misses(purchase_history(seed), actor), 10)

    def test_invalid_round_counts(self):
        for count in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                purchase_history(42, count)
