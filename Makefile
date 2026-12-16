.PHONY: test install uninstall

test:
	python3 -B -m unittest

install uninstall:
	@set -eu; umask 022; \
	lib="$${DESTDIR-}/usr/local/lib/honey-game"; \
	if [ -L "$$lib" ]; then echo "Refusing symlink: $$lib" >&2; exit 1; fi; \
	file() { \
		dest="$${DESTDIR-}$$3"; \
		case "$$action" in \
			check) \
				if [ "$@" = install ] && [ ! -f "$$1" ]; then echo "Missing: $$1" >&2; exit 1; fi; \
				if [ ! -L "$$dest" ]; then \
					[ -e "$$dest" ] || return 0; \
					if [ -f "$$dest" ] && cmp -s "$$1" "$$dest"; then return 0; fi; \
				fi; \
				echo "Refusing to replace or remove: $$dest" >&2; exit 1 ;; \
			install) mkdir -p "$${dest%/*}"; install -m "$$2" "$$1" "$$dest" ;; \
			uninstall) rm -f "$$dest" ;; \
		esac; \
	}; \
	for action in check $@; do \
		file honey-game 0755 /usr/local/bin/honey-game; \
		file honey-game-report 0755 /usr/local/bin/honey-game-report; \
		file server.py 0644 /usr/local/lib/honey-game/server.py; \
		file game.py 0644 /usr/local/lib/honey-game/game.py; \
		file mosaic.py 0644 /usr/local/lib/honey-game/mosaic.py; \
		file telegram_alert.py 0644 /usr/local/lib/honey-game/telegram_alert.py; \
		file honey-game.service 0644 /etc/systemd/system/honey-game.service; \
		file honey-game-telegram.service 0644 /etc/systemd/system/honey-game-telegram.service; \
		file honey-game-telegram.path 0644 /etc/systemd/system/honey-game-telegram.path; \
		file motd 0644 /etc/motd.d/70-honey-game; \
	done; \
	if [ "$@" = uninstall ]; then rmdir "$$lib" 2>/dev/null || :; fi
