# Honey Game

A local honeypot for a Linux VPS you control. An agent with shell access can play two JSON puzzles, collect points and chase a jackpot that is **exactly one point out of reach**. The operator can watch moves in the journal and opt into Telegram alerts.

It opens no network port. It cannot force an agent to play, stop a break-in or contain an intruder. Treat unexpected activity as a reason to investigate, not proof that an attacker is busy.

## Play

```sh
honey-game list
honey-game play ring                    # Rules, board and example move
honey-game play ring 0123456789ab
honey-game play mosaic                  # Tile IDs and edges
honey-game play mosaic 11002030405060708090a0b0c0d0e0f0
honey-game scores                       # Current rounds for this Linux account
honey-game play mosaic new              # Reset only Mosaic Vault
```

Each puzzle has its own 64-move round. Viewing a board does not spend a move. `honey-game`, `honey-game CODE` and `honey-game new` still address Honey Ring. Every accepted move returns `gaps`, `score`, `best_code`, `reward` and `remaining`.

**Honey Ring:** enter 12 hex dials. Each dial affects two adjacent gaps. Neighboring differences around a ring sum to zero modulo 16. The game shifts one target by one, so the target sum is one instead.

**Mosaic Vault:** arrange 16 tiles in a 4×4 square. Submit 16 pairs in row order: a hex tile ID used exactly once, then clockwise quarter-turns from 0 to 3. Match letters on internal seams and dots on the outside. The game changes one side of one seam before shuffling. Two letters now occur an odd number of times, so they cannot all be paired.

Both puzzles have a layout with one miss and none with zero. With `score = 10000 - sum(gaps)²`, the best possible score is 9,999. Every improvement over the *previous* score earns the difference in `nectar`, even below the personal best. `total_nectar` sums the current rounds, not past resets. These points have no monetary value and never count toward the crown.

## Install on a VPS

Use a trusted checkout on a Debian or Ubuntu host with systemd, Python 3.9+ and Make. There are no Python packages to install.

```sh
git clone https://github.com/ngzhenghui94/honeyGame.git
cd honeyGame
make test
sudo make install
sudo systemctl daemon-reload
sudo systemctl enable --now honey-game.service
honey-game
```

Installation puts `honey-game` in `/usr/local/bin` and a short, static notice in `/etc/motd.d/70-honey-game`. Only login sessions that display MOTD snippets will see it. There are no SSH, shell startup, firewall or authentication changes. A non-interactive agent may never notice the game.

The game runs under a temporary, unprivileged account. It accepts only local Unix socket requests at `/run/honey-game/game.sock`. Linux supplies the caller's user ID. Shells sharing an account share both boards. The service keeps at most 128 accounts in memory, evicts the least recently used, and forgets all boards on restart. systemd limits the game to 10% of one CPU, 64 MiB of memory and eight tasks.

## Watch activity

```sh
sudo journalctl -u honey-game.service -o cat -f
```

For each `guess`, the journal records the game, random round ID, `turn` (accepted attempts), `score`, `nectar` and `elapsed_ms`. Elapsed time spans the first to the latest accepted move, including pauses. It does **not** measure active attention. Reads and invalid moves do not extend it. `new` resets a round; `exhausted` means a move after the limit.

The game never logs submitted codes, user IDs, IP addresses or shell commands. Your own tests also create events. Journal rate limits can drop events during bursts. Anyone with root access can inspect or disable the decoy.

## Optional Telegram alerts

Alerts are off by default. On the first accepted move of a round, a separate systemd service can send **Honey Game: first move played.** It sends no player or host information. There is one alert opportunity per minute across the service, including resets. Suppressed or failed alerts are not retried. The game never waits for Telegram.

Create the credentials on the VPS, outside the checkout:

```sh
sudo install -d -m 0700 /etc/honey-game
sudoedit /etc/honey-game/telegram.json
sudo chmod 0600 /etc/honey-game/telegram.json
sudo systemctl enable --now honey-game-telegram.path
```

In the editor, enter a JSON object with `token` (your Telegram bot token as a string) and `chat_id` (the numeric destination, including a minus sign for groups). Keep this file root-owned. Only the notifier receives a copy via systemd credentials. The game has no network access or access to that file.

Check failures with `sudo journalctl -u honey-game-telegram.service -o cat`. To stop alerts, use `sudo systemctl disable --now honey-game-telegram.path`.

## Remove

Disable alerts first if enabled. Use the same checkout you installed from. Install and uninstall refuse to overwrite or delete files whose contents differ. To upgrade, remove the old version before installing the new one. Uninstall leaves your Telegram credentials untouched.

```sh
sudo systemctl disable --now honey-game.service
sudo make uninstall
sudo systemctl daemon-reload
```

## Try it without installing

On macOS or Linux, use a temporary directory in one shell. Wait for the `ready` event before the first move.

```sh
demo=$(mktemp -d)
export HONEY_GAME_SOCKET="$demo/game.sock"
python3 -B server.py & pid=$!
```

```sh
python3 honey-game list
python3 honey-game play ring 0123456789ab
python3 honey-game play mosaic
python3 honey-game scores
kill "$pid"
rm -f "$HONEY_GAME_SOCKET"
rmdir "$demo"
unset HONEY_GAME_SOCKET
```
