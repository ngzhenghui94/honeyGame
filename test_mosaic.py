import unittest
from collections import Counter
from random import Random
from unittest.mock import patch

from mosaic import Mosaic


class MosaicTests(unittest.TestCase):
    def setUp(self):
        rng = Random(42)
        with patch('mosaic._rng', rng), \
             patch.object(rng, 'shuffle', list.reverse), \
             patch.object(rng, 'randrange', side_effect=[0, 1, 2, 3] * 4):
            self.board = Mosaic()

    def test_move_format(self):
        start = Mosaic.initial
        self.assertEqual(start, '00102030405060708090a0b0c0d0e0f0')
        self.assertTrue(Mosaic.valid(start))
        self.assertNotEqual(start, Mosaic.example)
        self.assertTrue(Mosaic.valid(Mosaic.example))
        for code in (None, '', start[:-1], start + '00', start.upper(),
                     '10' + start[2:], 'g0' + start[2:], '04' + start[2:],
                     '0a' + start[2:], '0²' + start[2:]):
            with self.subTest(code=code):
                self.assertFalse(Mosaic.valid(code))

    def test_two_unpaired_letters_prevent_a_perfect_board(self):
        tiles = self.board.details()['tiles']
        self.assertEqual(set(tiles), set('0123456789abcdef'))
        counts = Counter(''.join(tiles.values()))
        self.assertEqual(counts.pop('.'), 16)
        self.assertEqual(sum(count % 2 for count in counts.values()), 2)

    def test_undo_shuffle_and_rotations_leaves_one_miss(self):
        witness = ''.join(f'{i:x}{-i % 4}' for i in reversed(range(16)))
        self.assertTrue(Mosaic.valid(witness))
        self.assertEqual(sum(self.board.gaps(witness)), 1)

    def test_dots_cannot_match_inside(self):
        with patch.dict(self.board._tiles, dict.fromkeys(Mosaic.initial[::2], '....')):
            self.assertEqual(self.board.gaps(Mosaic.initial),
                             [2, 2, 2, 1] * 3 + [1, 1, 1, 0])

    def test_clockwise_turn_and_rim_counts(self):
        tiles = dict.fromkeys(Mosaic.initial[::2], 'AAAA')
        tiles['0'] = 'AA..'  # One clockwise turn puts both dots on the rim.
        with patch.dict(self.board._tiles, tiles):
            rim = [2, 1, 1, 2] + [1, 0, 0, 1] * 2 + [2, 1, 1, 2]
            self.assertEqual(self.board.gaps(Mosaic.initial), rim)
            self.assertEqual(self.board.gaps('01' + Mosaic.initial[2:]), [0] + rim[1:])
