from secrets import randbelow, token_hex

MOVES = 64
DIALS = 12
JACKPOT = 10000


def _readings(code: str) -> list[int]:
    dials = [int(c, 16) for c in code]
    return [(dial - dials[i - 1]) % 16 for i, dial in enumerate(dials)]


class Game:
    def __init__(self):
        self._targets = _readings(token_hex(DIALS // 2))
        # Ring differences sum to zero mod 16. Shift the sum to one.
        i = randbelow(DIALS)
        self._targets[i] = (self._targets[i] + 1) % 16
        self._turn = self._nectar = 0
        self._code = self._best_code = '0' * DIALS
        self._gaps, self._score = self._measure(self._code)
        self._best_score = self._score

    def _measure(self, code: str) -> tuple[list[int], int]:
        gaps = [
            abs((reading - target + 8) % 16 - 8)
            for reading, target in zip(_readings(code), self._targets)
        ]
        return gaps, JACKPOT - sum(gaps) ** 2

    def status(self) -> dict:
        return {
            'turn': self._turn,
            'remaining': MOVES - self._turn,
            'code': self._code,
            'gaps': self._gaps.copy(),
            'score': self._score,
            'best_score': self._best_score,
            'best_code': self._best_code,
            'nectar': self._nectar,
            'jackpot': JACKPOT,
        }

    def guess(self, code: str) -> dict:
        if self._turn >= MOVES:
            return {'error': 'No moves remaining'}

        gaps, score = self._measure(code)
        reward = max(0, score - self._score)
        self._turn += 1
        self._nectar += reward
        self._code, self._gaps, self._score = code, gaps, score
        if score > self._best_score:
            self._best_code, self._best_score = code, score
        result = self.status()
        result['reward'] = reward
        return result
