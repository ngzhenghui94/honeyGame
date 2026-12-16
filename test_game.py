import unittest
from unittest.mock import patch

import game


class GameTests(unittest.TestCase):
    def setUp(self):
        # First reading wraps from f to 0; only the last target is 1.
        with patch('game.token_hex', return_value='000000000001'), \
             patch('game.randbelow', return_value=0):
            self.board = game.Game(game.Ring())

    def test_start_and_circular_distance_extremes(self):
        start = self.board.status()
        self.assertEqual(start, {
            'turn': 0, 'remaining': 64, 'elapsed_ms': 0, 'code': '0' * 12,
            'gaps': [0] * 11 + [1], 'score': 9999,
            'best_score': 9999, 'best_code': '0' * 12,
            'nectar': 0, 'jackpot': 10000,
            'milestones': [], 'score_cycles': 0,
        })
        worst = self.board.guess('08' * 6)
        self.assertEqual(worst['gaps'], [8] * 11 + [7])
        self.assertEqual(worst['score'], 10000 - 95 ** 2)
        self.assertEqual(worst['reward'], 0)
        worst['gaps'][0] = 0
        self.assertEqual(self.board.status()['gaps'][0], 8)

    def test_witness_is_one_short_and_updates_best(self):
        witness = '0123456789ab'
        with patch('game.token_hex', return_value=witness), \
             patch('game.randbelow', return_value=11):
            board = game.Game(game.Ring())
        start = board.status()
        self.assertEqual(start['gaps'], [5] + [1] * 10 + [2])
        result = board.guess(witness)
        self.assertEqual(result['gaps'], [0] * 11 + [1])
        self.assertEqual(result['score'], 9999)
        self.assertEqual(result['best_score'], 9999)
        self.assertEqual(result['best_code'], witness)
        self.assertEqual(result['reward'], 9999 - start['score'])

    def test_repeated_improvements_below_best_can_earn_more_than_jackpot(self):
        for cycle in (1, 2):
            low = self.board.guess('08' * 6)
            self.assertEqual(low['reward'], 0)
            high = self.board.guess('000000000003')
            self.assertEqual(high['score'], 9975)
            self.assertEqual(high['reward'], 9000)
            self.assertEqual(high['nectar'], 9000 * cycle)
            self.assertEqual(high['milestones'], [8000, 9000, 9900])
            self.assertEqual(high['score_cycles'], cycle // 2)
            self.assertEqual(high['best_score'], 9999)
            self.assertEqual(high['best_code'], '0' * 12)
            self.assertEqual(high['jackpot'], 10000)
        self.assertEqual(self.board.guess(high['code'])['reward'], 0)

    def test_only_submitted_scores_count_and_cycles_do_not_overlap(self):
        for i in range(3):
            low = self.board.guess('08' * 6)
            self.assertEqual(low['milestones'], [] if not i else [8000, 9000, 9900, 9999])
            high = self.board.guess('0' * 12)
            self.assertEqual(high['score_cycles'], (i + 1) // 2)
        self.assertEqual(high['nectar'], 27072)

    def test_last_move_counts_and_rejection_preserves_state(self):
        for _ in range(63):
            self.board.guess('08' * 6)
        last = self.board.guess('0' * 12)
        self.assertEqual(last['turn'], 64)
        self.assertEqual(last['remaining'], 0)
        self.assertEqual(last.pop('reward'), 9024)
        self.assertIn('error', self.board.guess('08' * 6))
        self.assertEqual(self.board.status(), last)
