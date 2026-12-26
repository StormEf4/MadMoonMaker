"""
The lattice a dungeon of the game's is built again on (temple.py, temple_props.py): its cells, each (column, row), and
its heights.
"""

import math

CELL = 60           # A cell's side: the game's temples are laid out in 30s
STEP = 15           # Heights are multiples of this
HOP = 45            # Link hops up this much without stopping (and down): two cells this far apart are joined
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def snap(y):
    return int(round(y / STEP)) * STEP


def cell_of(x, z):
    return int(math.floor(x / CELL)), int(math.floor(z / CELL))


def middle(c):
    """A cell's middle, (x, z)"""
    return c[0] * CELL + CELL // 2, c[1] * CELL + CELL // 2


def around(c, n):
    """The cells n steps from one"""
    return {(c[0] + i, c[1] + j) for i in range(-n, n + 1) for j in (n - abs(i), abs(i) - n)}


def near(c):
    return [(c[0] + dx, c[1] + dz) for dx, dz in SIDES]


def square(c, n):
    """The cells at most n from one on either side, itself with them"""
    return {(c[0] + i, c[1] + j) for i in range(-n, n + 1) for j in range(-n, n + 1)}


def between(a, b):
    """The cells the straight walk from one cell's middle to another's goes over"""
    n = 4 * max(abs(b[0] - a[0]), abs(b[1] - a[1]))
    return {(math.floor(a[0] + 0.5 + (b[0] - a[0]) * k / n), math.floor(a[1] + 0.5 + (b[1] - a[1]) * k / n))
            for k in range(n + 1)} if n else {a}
