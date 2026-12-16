"""One request per local connection. Only the kernel chooses the player."""

import json
import os
import re
import secrets
import socket
import struct
import sys
from collections import OrderedDict

from game import Game

SOCKET = os.environ.get("HONEY_GAME_SOCKET", "/run/honey-game/game.sock")
MAX_PLAYERS = 128
RULES = {
    "game": "Honey Game",
    "objective": "Score 10000 in one move to win the crown. Nectar is a separate reward.",
    "rules": "12 hex dials form a ring. Each dial affects two adjacent gaps. Score = 10000 - sum(gaps)^2. Each gain over the previous score pays nectar.",
    "example": "honey-game 100000000000",
    "commands": "honey-game [status | 12 hex digits | new]",
}


class Hive:
    def __init__(self):
        self.players = OrderedDict()

    def play(self, uid, request):
        if not re.fullmatch(rb"(status|new|[0-9a-fA-F]{12})\n", request):
            print('{"event":"invalid"}', flush=True)
            return {"error": "Invalid move", "commands": RULES["commands"]}

        command = request[:-1].decode("ascii").lower()
        if command == "new" or uid not in self.players:
            self.players[uid] = (secrets.token_hex(6), Game())
        self.players.move_to_end(uid)
        if len(self.players) > MAX_PLAYERS:
            self.players.popitem(last=False)
        round_id, game = self.players[uid]

        if command in ("status", "new"):
            event = command
            result = {**RULES, **game.status()}
        else:
            result = game.guess(command)
            event = "exhausted" if "error" in result else "guess"
        result["round"] = round_id
        if not result.get("remaining"):
            result["next"] = "honey-game new"

        # Never log submitted strings, peer credentials or environment values.
        record = {key: result[key] for key in ("turn", "score", "nectar") if key in result}
        print(json.dumps({"event": event, "round": round_id, **record}), flush=True)
        return result


def peer_uid(conn):
    if sys.platform == "linux":
        creds = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        return struct.unpack("iII", creds)[1]
    # Non-Linux demos are owner-only, in a private temporary directory.
    return os.getuid()


def serve():
    hive = Hive()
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
                    conn.settimeout(0.25)
                    try:
                        with conn.makefile("rb") as reader:
                            request = reader.readline(14)
                        reply = hive.play(peer_uid(conn), request)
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
