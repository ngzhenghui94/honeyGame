import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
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
        self.assertEqual(events[0], {"event": "guess", "round": before["round"], "game": "ring",
                                     "score": before["score"], "nectar": before["nectar"],
                                     "turn": 1, "elapsed_ms": 0})
        self.assertEqual(events[2:-1], [{"event": "invalid"}] * 5)

    def test_independent_games_and_scores(self):
        listing = self.hive.play(1000, b"list\n")
        self.assertIn("mosaic", listing["games"])
        self.assertEqual(self.hive.play(1000, b"scores\n")["scores"], {})
        ring = self.hive.play(1000, b"0123456789ab\n")
        self.assertEqual(self.hive.play(1000, b"play ring\n")["round"], ring["round"])
        board = self.hive.play(1000, b"play mosaic\n")
        self.assertIn("tiles", board)
        for bad in (b"play mosaic 0123456789ab\n", b"play other new\n", b"play ring new extra\n"):
            self.assertIn("error", self.hive.play(1000, bad))
        move = board["example"].removeprefix("honey-game ").encode() + b"\n"
        mosaic = self.hive.play(1000, move)
        self.assertEqual(mosaic["turn"], 1)
        summary = self.hive.play(1000, b"scores\n")
        self.assertEqual(summary["scores"]["mosaic"]["round"], mosaic["round"])
        self.assertEqual(summary["total_nectar"], ring["reward"] + mosaic["reward"])
        self.assertEqual(self.hive.play(1001, b"scores\n")["scores"], {})
        self.hive.play(1000, b"play mosaic new\n")
        self.assertEqual(self.hive.play(1000, b"status\n")["round"], ring["round"])

    @patch("game.monotonic_ns")
    def test_elapsed_time_only_moves_with_accepted_guesses(self, clock):
        clock.return_value = 0
        self.hive.play(1000, b"status\n")
        clock.return_value = 7_000_000_000
        first = self.hive.play(1000, b"0123456789ab\n")
        self.assertEqual(first["elapsed_ms"], 0)
        clock.return_value = 9_200_000_000
        second = self.hive.play(1000, b"play ring 123456789abc\n")
        self.assertEqual(second["elapsed_ms"], 2200)
        clock.return_value = 16_000_000_000
        self.hive.play(1000, b"invalid\n")
        self.assertEqual(self.hive.play(1000, b"status\n")["elapsed_ms"], 2200)
        self.assertEqual(self.hive.play(1000, b"new\n")["elapsed_ms"], 0)

    @patch("server.monotonic")
    def test_alert_on_first_move_only_with_global_cooldown(self, clock):
        with TemporaryDirectory() as directory:
            pulse = Path(directory) / "first-play"
            hive = Hive(pulse)
            clock.return_value = 1
            for request in (b"list\n", b"new\n", b"status\n", b"bad\n"):
                hive.play(1000, request)
            self.assertFalse(pulse.exists())
            hive.play(1000, b"0123456789ab\n")
            self.assertEqual(pulse.read_bytes(), b"")
            pulse.unlink()
            hive.play(1001, b"0123456789ab\n")
            clock.return_value = 61
            hive.play(1000, b"0123456789ab\n")
            self.assertFalse(pulse.exists())
            board = hive.play(1000, b"play mosaic\n")
            hive.play(1000, board["example"].removeprefix("honey-game ").encode() + b"\n")
            self.assertTrue(pulse.exists())

    def test_failed_notification_does_not_lose_a_move(self):
        with TemporaryDirectory() as directory:
            hive = Hive(Path(directory) / "missing" / "first-play")
            self.assertEqual(hive.play(1000, b"0123456789ab\n")["turn"], 1)
            self.assertEqual(hive.play(1000, b"status\n")["turn"], 1)
            events = [json.loads(line)["event"] for line in self.log.getvalue().splitlines()]
            self.assertEqual(events, ["alert_signal_failed", "guess", "status"])

    @patch("server.MAX_PLAYERS", 2)
    def test_only_the_least_recently_used_board_is_lost_under_pressure(self):
        for uid in (1000, 1001, 1000, 1002):
            self.hive.play(uid, b"aaaaaaaaaaaa\n")
        self.assertEqual(self.hive.play(1000, b"status\n")["turn"], 2)
        self.assertEqual(self.hive.play(1001, b"status\n")["turn"], 0)
