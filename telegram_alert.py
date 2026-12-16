"""Send one fixed first-move alert, independent of the game process."""

import http.client
import json
import os
import re
import ssl
import sys
from contextlib import closing
from pathlib import Path

RESPONSE_LIMIT = 16384


def credentials():
    directory = Path(os.environ["CREDENTIALS_DIRECTORY"])
    if not directory.is_absolute():
        raise ValueError
    config = json.loads((directory / "telegram.json").read_text(encoding="utf-8"))
    token, chat_id = config["token"], config["chat_id"]
    if not re.fullmatch(r"[1-9][0-9]*:[A-Za-z0-9_-]+", token):
        raise ValueError
    if not re.fullmatch(r"-?[1-9][0-9]*", str(chat_id)):
        raise ValueError
    return token, chat_id


def send(token, chat_id):
    body = json.dumps({"chat_id": chat_id, "text": "Honey Game: first move played."})
    with closing(http.client.HTTPSConnection(
        "api.telegram.org", timeout=5, context=ssl.create_default_context()
    )) as connection:
        connection.request("POST", f"/bot{token}/sendMessage", body,
                           {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                return False
            data = response.read(RESPONSE_LIMIT + 1)
            return len(data) <= RESPONSE_LIMIT and json.loads(data)["ok"] is True


def main():
    failure = "Honey Game: invalid Telegram configuration."
    try:
        token, chat_id = credentials()
        failure = "Honey Game: Telegram alert failed."
        if send(token, chat_id):
            return 0
    except (OSError, http.client.HTTPException, KeyError, TypeError, ValueError, RecursionError):
        # Exception details can contain the bot token or the destination.
        pass
    print(failure, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
