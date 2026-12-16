import json
from pathlib import Path
import subprocess
import sys
import unittest


REPORT = Path(__file__).with_name('honey-game-report')
EMPTY = {'moves': 0, 'first_moves': 0, 'second_moves': 0, 'max_elapsed_ms': 0}


class ReportTests(unittest.TestCase):
    def report(self, *records):
        lines = (r if isinstance(r, bytes) else json.dumps(r).encode() for r in records)
        result = subprocess.run([sys.executable, REPORT], input=b'\n'.join(lines),
                                capture_output=True, check=True)
        self.assertNotIn(b'private-marker', result.stderr)
        return json.loads(result.stdout)

    def test_empty_input(self):
        self.assertEqual(self.report(), {'ring': EMPTY, 'mosaic': EMPTY})

    def test_counts_only_observed_moves_even_when_repeated(self):
        first = dict(event='guess', game='ring', turn=1, elapsed_ms=0, round='private-marker')
        self.assertEqual(self.report(
            dict(event='guess', game='mosaic', turn=2, elapsed_ms=80),
            first,
            dict(event='guess', game='mosaic', turn=64, elapsed_ms=25),
            first,
            dict(event='guess', game='ring', turn=2, elapsed_ms=10),
        ), {
            'ring': {'moves': 3, 'first_moves': 2, 'second_moves': 1, 'max_elapsed_ms': 10},
            'mosaic': {'moves': 2, 'first_moves': 0, 'second_moves': 1, 'max_elapsed_ms': 80},
        })

    def test_skips_noise_and_invalid_records_then_continues(self):
        guess = dict(event='guess', game='ring', turn=1, elapsed_ms=7)
        self.assertEqual(self.report(
            b'private-marker: not JSON', b'{', [],
            b'{"event":"guess","game":"ring","turn":1,"elapsed_ms":8,"code":"\xff"}',
            dict(guess, event='status'), dict(guess, game='unknown'), dict(guess, game=[]),
            *({k: v for k, v in guess.items() if k != missing} for missing in guess),
            *(dict(guess, turn=t) for t in (0, 65, True, 1.0, '1')),
            *(dict(guess, elapsed_ms=ms) for ms in (-1, False, 7.0, '7')),
            guess,
        ), {
            'ring': {'moves': 1, 'first_moves': 1, 'second_moves': 0, 'max_elapsed_ms': 7},
            'mosaic': EMPTY,
        })
