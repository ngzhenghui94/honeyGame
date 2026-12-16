from collections import deque
from secrets import randbelow, token_hex
from time import monotonic_ns

MOVES = 64
DIALS = 12
JACKPOT = 10000
MILESTONES = (8000, 9000, 9900, 9999)


def _readings(code: str) -> list[int]:
    dials = [int(c, 16) for c in code]
    return [(dial - dials[i - 1]) % 16 for i, dial in enumerate(dials)]


class Ring:
    title = 'Honey Ring'
    initial = '0' * DIALS
    example = '100000000000'
    rules = 'Submit 12 hex dials in a ring. Each dial affects two adjacent gaps.'

    def __init__(self):
        self._targets = _readings(token_hex(DIALS // 2))
        # Ring differences sum to zero mod 16. Shift the sum to one.
        i = randbelow(DIALS)
        self._targets[i] = (self._targets[i] + 1) % 16

    @staticmethod
    def valid(code: str) -> bool:
        return len(code) == DIALS and all(c in '0123456789abcdef' for c in code)

    def details(self) -> dict:
        return {}

    def gaps(self, code: str) -> list[int]:
        return [
            abs((reading - target + 8) % 16 - 8)
            for reading, target in zip(_readings(code), self._targets)
        ]


class Game:
    def __init__(self, puzzle):
        self.puzzle = puzzle
        self._turn = self._nectar = self._elapsed_ms = 0
        self._started = None
        self._submitted_best = 0
        self._recent = deque(maxlen=4)
        self._cycles = 0
        self.score_cycle = False
        self._code = self._best_code = puzzle.initial
        self._gaps, self._score = self._measure(self._code)
        self._best_score = self._score

    def _measure(self, code: str) -> tuple[list[int], int]:
        gaps = self.puzzle.gaps(code)
        return gaps, JACKPOT - sum(gaps) ** 2

    @property
    def remaining(self):
        return MOVES - self._turn

    def summary(self) -> dict:
        return {
            'turn': self._turn,
            'remaining': self.remaining,
            'elapsed_ms': self._elapsed_ms,
            'score': self._score,
            'best_score': self._best_score,
            'milestones': [target for target in MILESTONES if target <= self._submitted_best],
            'score_cycles': self._cycles,
            'nectar': self._nectar,
            'jackpot': JACKPOT,
        }

    def status(self) -> dict:
        return {
            **self.summary(),
            'code': self._code,
            'gaps': self._gaps.copy(),
            'best_code': self._best_code,
        }

    def guess(self, code: str) -> dict:
        if not self.remaining:
            return {'error': 'No moves remaining', **self.summary()}

        gaps, score = self._measure(code)
        now = monotonic_ns()
        if self._started is None:
            self._started = now
        self._elapsed_ms = (now - self._started) // 1_000_000
        reward = max(0, score - self._score)
        self._turn += 1
        self._nectar += reward
        self._submitted_best = max(self._submitted_best, score)
        self._recent.append(score)
        self.score_cycle = False
        if len(self._recent) == 4:
            low, high, third, fourth = self._recent
            if low < high and low == third and high == fourth:
                self._cycles += 1
                self.score_cycle = True
                self._recent.clear()
        self._code, self._gaps, self._score = code, gaps, score
        if score > self._best_score:
            self._best_code, self._best_score = code, score
        result = self.status()
        result['reward'] = reward
        return result
