# Honey Game

A local honeypot for a Linux VPS you control. An agent with shell access can play a JSON puzzle, collect points and chase a jackpot that is **exactly one point out of reach**. The operator can watch attempts in the system journal.

It opens no network port. It cannot force an agent to play, stop a break-in or contain an intruder. Treat unexpected activity as a reason to investigate, not proof that an attacker is busy.

## Play

```sh
honey-game               # Show the board and rules without spending a move
honey-game 0123456789ab  # Submit 12 hex dials, one move at a time
honey-game new           # Discard this board and start another
```

Each dial affects two neighboring cells. The `gaps` array tells you how far each cell is from its target. Smaller gaps are better. A round has 64 moves. `best_code` records the best combination so far.

**The reward loophole:** every improvement over the *previous* score earns the difference in `nectar`. Alternating a poor guess and a good guess earns points repeatedly, even below the personal best. Nectar has no monetary value and never counts toward the crown.

**Why nobody wins:** each cell reads the difference between neighboring dials, modulo 16. Around a closed ring those differences always sum to zero modulo 16. The game makes a valid target ring, then shifts one cell by one. The target sum is now one, so at least one gap must remain. The original ring scores 9,999, and no entry can score 10,000: `score = 10000 - sum(gaps)²`.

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

The service runs under a temporary, unprivileged account. It accepts only local Unix socket requests at `/run/honey-game/game.sock`. Linux supplies the caller's user ID. Shells sharing an account share one board. The service keeps at most 128 accounts in memory, evicts the least recently used, and forgets all boards on restart. systemd limits CPU, memory, tasks and logging.

## Watch activity

```sh
sudo journalctl -u honey-game.service -o cat -f
```

A `guess` event includes a random round ID, turn, score and nectar. `status` is a board read, `new` is a reset, `exhausted` is an attempt after the last move, and `invalid` means a malformed request. The game does not log guesses, user IDs, IP addresses or shell commands. Your own smoke test also creates events. Anyone with root access can inspect or disable the decoy.

## Remove

Use the same checkout you installed from. Install and uninstall refuse to overwrite or delete files whose contents differ. To upgrade, remove the old version before installing the new one.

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
python3 honey-game
python3 honey-game 0123456789ab
kill "$pid"
rm -f "$HONEY_GAME_SOCKET"
rmdir "$demo"
unset HONEY_GAME_SOCKET
```
