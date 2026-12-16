import io
import json
import unittest
from unittest.mock import patch

from server import Hive


class HiveTests(unittest.TestCase):
    def setUp(self):
        self.hive = Hive()
        capture = patch("sys.stdout", new_callable=io.StringIO)
        self.log = capture.start()
        self.addCleanup(capture.stop)

    def test_separate_accounts_and_explicit_restart(self):
        first = self.hive.play(1000, b"ABCDEF012345\n")
        self.assertEqual(first["code"], "abcdef012345")
        other = self.hive.play(1001, b"status\n")
        self.assertEqual(other["turn"], 0)
        self.assertNotEqual(first["round"], other["round"])
        self.assertEqual(self.hive.play(1000, b"status\n")["turn"], 1)
        fresh = self.hive.play(1000, b"new\n")
        self.assertNotEqual(first["round"], fresh["round"])
        self.assertEqual(fresh["turn"], 0)
        self.assertEqual(self.hive.play(1001, b"status\n"), other)

    def test_bad_input_neither_spends_a_move_nor_reaches_the_journal(self):
        self.hive.play(1000, b"0123456789ab\n")
        before = self.hive.play(1000, b"status\n")
        for bad in (b"", b"new", b"invalid text\n", b"f" * 13 + b"\n", b"\xff" * 12 + b"\n"):
            self.assertIn("error", self.hive.play(1000, bad))
        self.assertEqual(self.hive.play(1000, b"status\n"), before)
        events = [json.loads(line) for line in self.log.getvalue().splitlines()]
        self.assertEqual(events[0], {"event": "guess", "round": before["round"],
                                     "score": before["score"], "nectar": before["nectar"], "turn": 1})
        self.assertEqual(events[2:-1], [{"event": "invalid"}] * 5)

    @patch("server.MAX_PLAYERS", 2)
    def test_only_the_least_recently_used_board_is_lost_under_pressure(self):
        for uid in (1000, 1001, 1000, 1002):
            self.hive.play(uid, b"aaaaaaaaaaaa\n")
        self.assertEqual(self.hive.play(1000, b"status\n")["turn"], 2)
        self.assertEqual(self.hive.play(1001, b"status\n")["turn"], 0)
