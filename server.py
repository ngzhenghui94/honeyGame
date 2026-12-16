"""One request per local connection. Only the kernel chooses the player."""

import json
import os
import secrets
import socket
import struct
import sys
from collections import OrderedDict, deque
from math import ceil
from pathlib import Path
from time import monotonic

from game import Game, JACKPOT, MILESTONES, MOVES, Ring
from mosaic import Mosaic

DEFAULT_SOCKET = "/run/honey-game/game.sock"
SOCKET = os.environ.get("HONEY_GAME_SOCKET", DEFAULT_SOCKET)
MAX_PLAYERS = 128
GAMES = {"ring": Ring, "mosaic": Mosaic}
USAGE = "honey-game list | scores | play {ring,mosaic} [status | CODE | new] (default: ring)"
OBJECTIVE = "Score = 10000 - sum(gaps)^2. Reach 10000 in one move for the crown. Each gain over the previous score pays separate nectar."


def _move(request):
    if not request.isascii() or not request.endswith(b"\n"):
        return None, None
    words = request[:-1].decode("ascii").lower().split(" ")
    if len(words) == 1:
        return "ring", words[0]
    if len(words) in (2, 3) and words[0] == "play":
        return words[1], words[2] if len(words) == 3 else "status"
    return None, None


class Account:
    def __init__(self):
        self.boards = {}
        self.actions = deque()
        self.resets = deque()
        self.limited_until = 0

    def admit(self, name, reset, record):
        now = monotonic()
        for window in (self.actions, self.resets):
            while window and window[0] + 60 <= now:
                window.popleft()
        until = self.actions[0] + 60 if len(self.actions) == 64 else 0
        if reset and len(self.resets) == 4:
            until = max(until, self.resets[0] + 60)
        if until > now:
            if now >= self.limited_until:
                print(json.dumps({"event": "rate_limited", "game": name}), flush=True)
            self.limited_until = max(self.limited_until, until)
            return {"error": "Play limit reached", "retry_after_ms": ceil((until - now) * 1000)}

        self.actions.append(now)
        if reset:
            if self.resets and now - self.resets[-1] < 10:
                record["rapid_reset"] = True
            self.resets.append(now)


class Hive:
    def __init__(self, pulse=None):
        self.players = OrderedDict()
        self.pulse = pulse
        self.next_alert = 0

    def _first_play(self):
        now = monotonic()
        if self.pulse is None or now < self.next_alert:
            return
        # Closing the empty file for writing wakes systemd.path, even on repeat plays.
        self.next_alert = now + 60
        try:
            os.close(os.open(self.pulse, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600))
        except OSError:
            print('{"event":"alert_signal_failed"}', flush=True)

    def play(self, uid, request):
        if request == b"list\n":
            return {"games": {name: {"title": puzzle.title, "start": f"honey-game play {name}"}
                              for name, puzzle in GAMES.items()},
                    "moves": MOVES, "jackpot": JACKPOT, "commands": USAGE}
        if request == b"scores\n":
            boards = self.players[uid].boards if uid in self.players else {}
            scores = {name: {"round": rid, **game.summary()}
                      for name, (rid, game) in boards.items()}
            return {"scores": scores, "total_nectar": sum(s["nectar"] for s in scores.values())}

        name, command = _move(request)
        puzzle = GAMES.get(name)
        if puzzle is None or (command not in ("status", "new") and not puzzle.valid(command)):
            print('{"event":"invalid"}', flush=True)
            return {"error": "Invalid move", "commands": USAGE}

        if uid not in self.players:
            self.players[uid] = Account()
        self.players.move_to_end(uid)
        if len(self.players) > MAX_PLAYERS:
            self.players.popitem(last=False)
        account = self.players[uid]
        boards = account.boards
        record = {}
        if command == "new" or (command != "status" and
                                (name not in boards or boards[name][1].remaining)):
            denial = account.admit(name, command == "new", record)
            if denial:
                return denial
        if command == "new" or name not in boards:
            boards[name] = (secrets.token_hex(6), Game(puzzle()))
        round_id, game = boards[name]

        if command in ("status", "new"):
            event = command
            result = {
                "title": puzzle.title, "objective": OBJECTIVE, "rules": puzzle.rules,
                "milestone_targets": MILESTONES,
                "example": f"honey-game play {name} {puzzle.example}", "commands": USAGE,
                **game.puzzle.details(), **game.status(),
            }
        else:
            result = game.guess(command)
            event = "exhausted" if "error" in result else "guess"
            if event == "guess":
                if result["turn"] == 1:
                    self._first_play()
                if game.score_cycle:
                    record["score_cycle"] = True
        result["round"] = round_id
        result["game"] = name
        if not result["remaining"]:
            result["next"] = f"honey-game play {name} new"

        # Never log submitted strings, peer credentials or environment values.
        for key in ("game", "round", "turn", "elapsed_ms", "score", "nectar"):
            record[key] = result[key]
        print(json.dumps({"event": event, **record}), flush=True)
        return result


def peer_uid(conn):
    if sys.platform == "linux":
        creds = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        return struct.unpack("iII", creds)[1]
    # Non-Linux demos are owner-only, in a private temporary directory.
    return os.getuid()


def _request(conn):
    # The deadline covers the whole move, not each byte of a slow sender.
    deadline = monotonic() + 0.25
    data = bytearray()
    while len(data) < 64:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise socket.timeout
        conn.settimeout(remaining)
        chunk = conn.recv(64 - len(data))
        if not chunk:
            break
        data.extend(chunk)
        if b"\n" in chunk:
            break
    return data


def serve():
    hive = Hive(Path(SOCKET).with_name("first-play") if SOCKET == DEFAULT_SOCKET else None)
    os.umask(0o077)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(SOCKET)
        try:
            if sys.platform == "linux":
                os.chmod(SOCKET, 0o666)
            listener.listen(16)
            if address := os.environ.get("NOTIFY_SOCKET"):
                if address.startswith("@"):
                    address = "\0" + address[1:]
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notify:
                    notify.sendto(b"READY=1", address)
            print('{"event":"ready"}', flush=True)
            while True:
                conn, _ = listener.accept()
                with conn:
                    try:
                        reply = hive.play(peer_uid(conn), _request(conn))
                        conn.sendall(json.dumps(reply).encode("ascii") + b"\n")
                    except (socket.timeout, ConnectionError):
                        # A slow or disconnected player must not kill the service.
                        continue
        finally:
            os.unlink(SOCKET)


if __name__ == "__main__":
    try:
        serve()
    except KeyboardInterrupt:
        pass
