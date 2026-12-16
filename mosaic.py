from secrets import SystemRandom

_IDS = '0123456789abcdef'
_ID_SET = frozenset(_IDS)
_LETTERS = 'ABCDEFGH'
_SEAMS = [(i, 1, i + 1) for i in range(16) if i % 4 != 3]
_SEAMS.extend((i, 2, i + 4) for i in range(12))
_rng = SystemRandom()


def _rotate(edges: str, turns: int) -> str:
    return edges[-turns:] + edges[:-turns] if turns else edges


class Mosaic:
    title = 'Mosaic Vault'
    initial = ''.join(tile + '0' for tile in _IDS)
    example = '11002030405060708090a0b0c0d0e0f0'
    rules = (
        'Fill a 4x4 grid in row-major order with 16 pairs: tile ID (0-f, each once) '
        'then clockwise quarter-turns (0-3). Tiles list edges north, east, south, west. '
        'Match equal letters inside; dots belong only on the rim. Each gap counts '
        'bad east and south seams or rim edges, plus bad north and west rim edges.'
    )

    @staticmethod
    def valid(code: str) -> bool:
        return (isinstance(code, str) and len(code) == 32
                and set(code[::2]) == _ID_SET
                and all(turn in '0123' for turn in code[1::2]))

    def __init__(self):
        board = [['.'] * 4 for _ in _IDS]
        for i, side, neighbor in _SEAMS:
            board[i][side] = board[neighbor][(side + 2) % 4] = _rng.choice(_LETTERS)

        # A perfect board pairs every letter. Break one pair to leave two odd counts.
        i, side, _ = _rng.choice(_SEAMS)
        board[i][side] = _rng.choice(_LETTERS.replace(board[i][side], ''))
        _rng.shuffle(board)
        self._tiles = {
            tile: _rotate(''.join(edges), _rng.randrange(4))
            for tile, edges in zip(_IDS, board)
        }

    def details(self) -> dict:
        return {'tiles': self._tiles.copy()}

    def gaps(self, code: str) -> list[int]:
        board = [_rotate(self._tiles[code[i]], int(code[i + 1])) for i in range(0, 32, 2)]
        gaps = []
        for i, (north, east, south, west) in enumerate(board):
            right = i % 4 == 3
            bottom = i >= 12
            gaps.append(sum((
                i < 4 and north != '.',
                i % 4 == 0 and west != '.',
                east != '.' if right else east == '.' or east != board[i + 1][3],
                south != '.' if bottom else south == '.' or south != board[i + 4][0],
            )))
        return gaps
