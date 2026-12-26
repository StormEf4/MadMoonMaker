"""
What else the game has in its dungeons, put back by temple.py where it was: its grass and its flowers, its flames, its
ice, its traps and its lifts, what hangs from its ceilings and what floats on its water. Each is the maker's own prop
(parts/props.py), to be taken, turned and set like any other.

  read(a)                what one of the game's actors is here ({"prop", its fields, "along": what it goes along}), or None:
                         READ, by Majora's Mask's actors (ootroom.py gives Ocarina of Time's as the one each is like)
  ringed(d, f, ...)      a chest the game has in a ring of fire, before the dungeon's played on paper
  Rest(d, rt, top).run() a scene's, once all its floors have what they can't do without

They go in last of all: a floor's ways, chests, switches, locks and creatures have their places first, and each of
these takes the free one nearest its own (PUT: what kind of place, and how many a room has at most). Never in the only
way on, by a door or a stair, where a boss is fought, or past the memory a room has for them; one with no place left near
its own is left out. What's burnt, melted, broken or pounded has its own switch flag of the game's.
"""

import math
from collections import Counter, namedtuple

from .lattice import CELL, HOP, STEP, around, between, cell_of, middle, near, square
from .parts import props, puzzles

BYTES = 96 * 1024   # What a room's props may take of its objects' space, over what the rest of it does
POLYGONS = 200      # ... and of the moving things' collision (544 for all that's loaded: a room and the one next to it)
UP_MOST = 150       # A place this far over or under a thing's own isn't near it
CALM = 2            # Nothing that's solid or hurts is within this many cells of a door or a stair's end
NONE = 0x7F         # A switch flag that's none
VISIT = range(0x5F, 0x3F, -1)  # Switch flags kept for a visit, for what has none of its own and needs one
WEB_UP = 180        # A web's wall is this high
LINK_UNDER = 75     # What hangs over a floor, a target or a lift passing: this far over it, to walk under
HANGS = {"icicle": 120, "great_icicle": 225, "beehive": 40}  # How far down what hangs from a ceiling reaches
DROPS = {v: k for k, v in puzzles.DROPS.items()}
KEEPS = ("GAMEPLAY_KEEP", "GAMEPLAY_DANGEON_KEEP", "GAMEPLAY_FIELD_KEEP")

# ---------------------------------------------------------------------------------------------------------------------
# What each of the game's is

# A flame's colours (z_en_light.c), and the one a torch burns with
FLAMES = ("orange", "orange", "blue", "green", "orange", "orange", "green", "blue", "pink", "gold", "yellow", "lime",
          "pink", "violet", "cyan", "cyan")
TREES = {0: "large", 1: "medium", 2: "small", 5: "leafy", 10: "village"}
SHRUBS = {11: "small", 12: "large", 17: "dark", 18: "dark_large"}


def prop(name, **fields):
    return dict({"prop": name}, **{k: v for k, v in fields.items() if v is not None})


def drop(n):
    return DROPS.get(n) if DROPS.get(n) != "nothing" else None


def flag(n):
    return None if n & 0x7F == NONE else n & 0x7F


def paced(n, slow, normal, fast):
    """The speed nearest one of the game's"""
    return min((("normal", normal), ("slow", slow), ("fast", fast)), key=lambda s: abs(s[1] - n))[0]


def way(n, start=0, round_=False):
    """A path of the scene's: its number, the point it starts at and whether it goes on from its last to its first"""
    return {"path": n, "from": start, "round": round_}


def _wood(p, rot):
    kind = p & 0xFF
    return prop("shrub", variant=SHRUBS[kind]) if kind in SHRUBS else prop("tree", variant=TREES.get(kind, "medium"))


def _mine(p, rot):
    kind = (p >> 12) & 3  # (0: one that goes along a path, in no dungeon of either game's)
    return prop("hanging_mine" if kind == 1 else "sea_mine", chain=p & 0x3F) if kind else None


def _icicle(p, rot):
    return prop("icicle", variant={1: "falls", 2: "grows_again"}[p & 3]) if p & 3 in (1, 2) else prop("ice_spike")


def _hookshot(p, rot):
    colour = {0: "blue", 1: "sand", 2: "green", 3: "white"}[(p >> 6) & 3]
    if p & 3 == 2:
        return prop("hookshot_target", colour=colour)
    return prop("hookshot_post", variant="rises" if p & 3 == 1 else "still", colour=colour,
                moves_on=flag(p >> 8) if p & 3 == 1 else None)


def _lift(p, rot, name):
    return prop(name, speed=paced(rot[2], 15, 30, 60), moves_on=flag(rot[0]) if p & 0x2000 else None,
                along=way(p & 0x7F, (p >> 7) & 0x1F, bool(p & 0x1000)))


def _boulder(p, rot):
    return prop("boulder", variant={1: "wood", 2: "snow"}.get(p >> 14, "stone"), size="small" if (p >> 12) & 3 else "big",
                speed=paced(rot[0], 0, 2, 4), breaks=True if (p >> 8) & 3 == 1 else None,
                along=way(p & 0xFF, 0, (p >> 8) & 3 == 0))


def _rolls(p, rot, name, sizes):
    return prop(name, size=sizes[min((p >> 14) & 3, len(sizes) - 1)], speed=paced((p >> 7) & 7, 0, 2, 5),
                wait=((p >> 10) & 7) / 2, along=way(p & 0x7F) if p & 0x7F != NONE else None)


def _rocks(p, rot):
    """En_Ishi's: a small rock, or a silver boulder, whose like without the field's keep is the brown one"""
    return prop("brown_boulder", sets=flag(p >> 9)) if p & 1 else prop("rock")


READ = {
    # What grows, and lives
    "ACTOR_EN_KUSA": lambda p, rot: prop("grass", variant="regrows" if p & 3 == 1 else None),
    "ACTOR_EN_WOOD02": _wood,
    "ACTOR_OBJ_ETCETERA": lambda p, rot: prop("deku_flower", variant="gold" if (p >> 7) & 0x1F > 1 else None),
    "ACTOR_EN_BOMBF": lambda p, rot: prop("bomb_flower"),
    "ACTOR_BG_LOTUS": lambda p, rot: prop("water_lily"),
    "ACTOR_EN_COW": lambda p, rot: prop("cow"),
    "ACTOR_EN_FISH": lambda p, rot: prop("fish"),
    "ACTOR_OBJ_MURE": lambda p, rot: {2: prop("fish", variant="many" if p >> 12 > 4 else None),
                                      3: prop("bugs")}.get(p & 0x1F),
    # What burns
    "ACTOR_EN_LIGHT": lambda p, rot: {"flame": FLAMES[p & 0xF]},
    "ACTOR_BG_SPOUT_FIRE": lambda p, rot: prop("flame_jet"),
    "ACTOR_EN_HONOTRAP": lambda p, rot: prop("fire_eye", variant="three" if p & 0xFF == 3 else None),
    "ACTOR_OBJ_FIRESHIELD": lambda p, rot: prop("fire_ring", size=("small", "medium", "large", "large")[(p >> 14) & 3],
                                                gone_on=flag(p)),
    # What rolls, swings and falls
    "ACTOR_EN_GOROIWA": _boulder,
    "ACTOR_OBJ_SPINYROLL": lambda p, rot: _rolls(p, rot, "spiked_log", ("short", "long", "longest")),
    "ACTOR_OBJ_VSPINYROLL": lambda p, rot: _rolls(p & 0x7FFF, rot, "spiked_post", ("short", "tall")),
    "ACTOR_OBJ_TOGE": lambda p, rot: prop("blade_trap", variant="springs" if rot[2] else None,
                                          size="big" if p & 0x4000 else None, speed=paced((p >> 8) & 7, 1, 4, 7),
                                          wait=((p >> 11) & 7) / 2, along=way(p & 0xFF)),
    "ACTOR_OBJ_MINE": _mine,
    "ACTOR_EN_TUBO_TRAP": lambda p, rot: prop("flying_pot"),
    "ACTOR_EN_WATER_EFFECT": lambda p, rot: prop("falling_rocks" if p == 1 else "dripping_water"),
    # What's frozen, and what's in the way
    "ACTOR_BG_ICICLE": _icicle,
    "ACTOR_OBJ_BIGICICLE": lambda p, rot: prop("great_icicle", sets=flag(p) if p & 0xFF != 0xFF else None),
    "ACTOR_OBJ_ICE_POLY": lambda p, rot: prop("ice_block", sets=flag(p >> 8) if p >> 8 != 0xFF else None, size=min(
        (("small", 60), ("medium", 100), ("large", 180)), key=lambda s: abs(s[1] - (p & 0xFF)))[0]),
    "ACTOR_OBJ_SNOWBALL": lambda p, rot: prop("great_snowball", drop=drop(p & 0x3F)),
    "ACTOR_OBJ_SNOWBALL2": lambda p, rot: prop("snowball", drop=drop(p & 0x3F)),
    "ACTOR_OBJ_BOMBIWA": lambda p, rot: prop("brown_boulder", variant="flat" if p & 0x100 else None, sets=flag(p)),
    "ACTOR_OBJ_HAMISHI": lambda p, rot: prop("brown_boulder", sets=flag(p)),
    "ACTOR_EN_ISHI": _rocks,
    "ACTOR_OBJ_TARU": lambda p, rot: None if p & 0x80 else prop("barrel", drop=drop(p & 0x1F)),
    "ACTOR_OBJ_COMB": lambda p, rot: prop("beehive", variant="bees", drop=drop(p & 0x1F)) if p & 0x80 else prop(
        "beehive", drop=drop(p & 0x3F)),
    "ACTOR_OBJ_LIGHTBLOCK": lambda p, rot: prop("sun_block", size="large" if p & 1 else None, sets=flag(p >> 8)),
    "ACTOR_BG_SPDWEB": lambda p, rot: prop("web", variant="wall" if p & 0xFF == 1 else "floor", sets=flag(p >> 8)),
    "ACTOR_OBJ_SPIDERTENT": lambda p, rot: prop("web_tent", variant="narrow" if p & 1 else None, sets=flag(p >> 8)),
    "ACTOR_BG_DKJAIL_IVY": lambda p, rot: prop("ivy", sets=flag(p)),
    # What Link stands on, is pulled to and works
    "ACTOR_OBJ_DANPEILIFT": lambda p, rot: _lift(p & 0x1FFF, rot, "deku_lift"),
    "ACTOR_OBJ_RAILLIFT": lambda p, rot: _lift(p, rot, "flower_lift" if p & 0x8000 else "wooden_lift"),
    "ACTOR_OBJ_LIFT": lambda p, rot: prop("falling_lift", size="small" if p & 2 else None),
    "ACTOR_OBJ_BOAT": lambda p, rot: prop("boat", along=way((p >> 7) & 0x1F, 0, bool(p & 0x4000))),
    "ACTOR_OBJ_ROTLIFT": lambda p, rot: prop("spinning_flowers", variant="spikes" if p & 1 else "gold" if p & 0x4000 else None),
    "ACTOR_OBJ_VISIBLOCK": lambda p, rot: prop("lens_platform"),
    "ACTOR_OBJ_HUNSUI": lambda p, rot: prop("water_jet", variant="bobs" if p >> 12 == 2 else None),
    "ACTOR_OBJ_HSBLOCK": _hookshot,
    "ACTOR_BG_HAKUGIN_SWITCH": lambda p, rot: prop("goron_switch", sets=flag(p >> 8)),
    # The rest
    "ACTOR_OBJ_MURE3": lambda p, rot: prop("rupees", variant={2: "ring", 1: "row", 0: "column"}.get(p >> 13, "ring"),
                                           sets=flag(p)),
    "ACTOR_EN_TEST5": lambda p, rot: prop("spring", variant="hot" if p else None),
    "ACTOR_EN_HATA": lambda p, rot: prop("flag"),
    "ACTOR_DEMO_KANKYO": lambda p, rot: prop("sparkles"),
}


def read(a):
    call = READ.get(a["actor"])
    return call and call(a["params"] & 0xFFFF, a["rot"])


# ---------------------------------------------------------------------------------------------------------------------
# Where each goes

# how: what kind of place it takes (Space.on_<how>); most: how many a room has; reach: how many cells from its own place;
# wide: what it covers (0 its cell, 1 the four beside it too, 2 all those round it); stops: Link doesn't walk through it;
# hurts: it's kept off the ends of ways; polygons: those of its own that move. The first take their places first
Place = namedtuple("Place", "how most reach wide stops hurts polygons", defaults=(2, 0, False, False, 0))
PUT = {
    "fire_ring": Place("ring", 4, 1, 1, True, True),
    "boulder": Place("roll", 4, hurts=True),
    "blade_trap": Place("roll", 8, hurts=True),
    "spiked_log": Place("swing", 6, hurts=True, polygons=6),
    "spiked_post": Place("swing", 6, hurts=True, polygons=10),
    "boat": Place("ride", 2, polygons=64),
    "flower_lift": Place("ride", 3, polygons=12),
    "wooden_lift": Place("ride", 3, polygons=24),
    "deku_lift": Place("ride", 4, polygons=12),
    "spinning_flowers": Place("over", 3, 1, polygons=48),
    "falling_lift": Place("over", 4, 1, polygons=12),
    "lens_platform": Place("over", 4, 1, polygons=12),
    "goron_switch": Place("floor", 3, 3, 2, True, polygons=24),
    "web_tent": Place("floor", 3, 3, 2, True, polygons=24),
    "great_snowball": Place("floor", 3, 3, 2, True),
    "sun_block": Place("floor", 4, 3, 1, True, polygons=12),
    "ice_block": Place("floor", 8, 3, 0, True),
    "brown_boulder": Place("floor", 4, 3, 1, True),
    "hookshot_post": Place("floor", 4, 3, 0, True, polygons=12),
    "cow": Place("floor", 2, 3, 1, True),
    "tree": Place("floor", 4, 3, 0, True),
    "shrub": Place("floor", 6, 3, 0, True),
    "flag": Place("floor", 4, 3, 0, True, polygons=8),
    "ice_spike": Place("floor", 14, 2, 0, True, True, 13),
    "flame_jet": Place("floor", 24, 1, 0, True, True),
    "flame": Place("flame", 12, 2, 0, True),
    "water_jet": Place("jet", 4, 3, polygons=4),
    "deku_flower": Place("floor", 14, 2, polygons=12),
    "snowball": Place("floor", 10, 3, 0, True),
    "barrel": Place("floor", 6, 3, 0, True, polygons=16),
    "flying_pot": Place("floor", 6, 3, hurts=True),
    "bomb_flower": Place("floor", 14, 2),
    "rock": Place("floor", 14, 2),
    "rupees": Place("floor", 1, 3, 1),
    "bugs": Place("floor", 2, 4),
    "sparkles": Place("floor", 1, 4),
    "grass": Place("floor", 20, 2),
    "web": Place("wall", 3, 4, polygons=28),
    "ivy": Place("wall", 2, 4, polygons=2),
    "fire_eye": Place("wall", 4, 3, hurts=True),
    "hookshot_target": Place("wall", 8, 4, polygons=12),
    "great_icicle": Place("ceiling", 4, 1, hurts=True),
    "icicle": Place("ceiling", 14, 1, hurts=True, polygons=13),
    "hanging_mine": Place("ceiling", 10, 1, hurts=True),
    "falling_rocks": Place("ceiling", 4, 1, hurts=True),
    "beehive": Place("ceiling", 8, 1),
    "dripping_water": Place("ceiling", 6, 1),
    "water_lily": Place("water", 12, 2, 1, polygons=12),
    "sea_mine": Place("water", 8, 2, hurts=True),
    "fish": Place("water", 3, 4),
    "spring": Place("water", 2, 4),
}
CALMING = ("grass", "deku_flower", "water_lily", "fish", "bugs", "spring", "sparkles", "web", "ivy", "hookshot_target",
           "dripping_water", "water_jet", "rupees")  # What a room with a boss in it may have: nothing in the fight's way
WIDE = {("ice_block", "medium"): 1, ("ice_block", "large"): 2, ("sun_block", "large"): 2, ("fire_ring", "large"): 2}
TALL = {"web": WEB_UP, "ivy": 112}  # What a wall it lies against has to be
BROAD = ("web",)    # ... and as far along on either side
FLAME_UP = 52       # Where a torch burns, over its foot
LINK_MINE, DEEP_MINE = 12, 10  # A mine's chain: a link, and what's over its first
LOG_UP = 15         # A log over the floor it's lowest on
JET_UP = 240        # What a jet of water lifts
SPAN = 6            # How far the arms of the flowers that turn reach, in cells
TOPS = {"falling_lift": 10, "lens_platform": 20}  # How high what Link stands on is over its actor's own place, where it is
LIFT_DEEP = 60      # A lift's own depth, under what he stands on
BESIDE_WAYS = ((0, -1, 0), (-1, 0, 90), (0, 1, 180), (1, 0, 270))  # A wall's side of a cell, and the yaw out of it


def cover(c, wide):
    return {c} if wide == 0 else {c, *near(c)} if wide == 1 else square(c, 1)


def wideness(got):
    return WIDE.get((got["prop"], got.get("size")), PUT[got["prop"]].wide)


def roof(got):
    """How high a ceiling it needs over the floor, for Link to walk under it"""
    return HANGS.get(got.get("prop"), 0) + LINK_UNDER


def ringed(d, f, cell, a):
    """The ring of fire the game has round a chest (one of its room's actors `a`'s), if it can be here: ({"size", "flag"},
    its cells, the one Link stands on outside it), or None. Nothing else is reached only through it"""
    for b in f.room.read["actors"]:
        if b["actor"] != "ACTOR_OBJ_FIRESHIELD" or math.dist(a["pos"], b["pos"]) > CELL / 2:
            continue
        got = read(b)
        got["size"] = "large" if got["size"] == "large" else "medium"
        cells = cover(cell, wideness(got)) & f.h.keys()
        out = [n for c in cells for n in near(c) if n in f.seen and n not in cells and n not in f.solid]
        if "gone_on" in got and out and f.whole_without(*cells) and \
                not cells & (f.used | f.flat | f.water.keys() | f.pads.keys()):
            stand = min(out, key=lambda n: (abs(n[0] - cell[0]) + abs(n[1] - cell[1]), n))
            return {"size": got["size"], "flag": d.switch(got["gone_on"])}, cells, stand
    return None


class Space:
    """One floor's free places, and what the game's things there have taken"""

    def __init__(self, rest, f):
        self.rest, self.d, self.f, self.top = rest, rest.d, f, rest.top(f)
        ways = [w for w in self.d.ways if f in w.floors]
        ends = {c for w in ways for side in (0, 1) if w.floors[side] is f for c in w.steps(side)}
        self.calm = {n for c in ends | set(f.ends) | set(f.pads) | {f.start} for n in square(c, CALM)}
        lines = [(w.axis, w.line) for w in ways]
        self.kept = f.used | f.flat | f.solid | set(f.pads) | set(f.gates) | set(f.face.values()) | set(f.slopes(lines))
        self.hung, self.walls = set(), set()  # Cells with something over them, and (cell, yaw) with something on the wall
        self.tracks = set()                   # Cells something goes along
        self.count, self.objects, self.polygons = Counter(), {}, 0
        self.fight = f is self.d.lair or "boss" in f.kinds

    # ------------------------------------------------------------------------------------- asked by all of them

    def put(self, a, got):
        name = got.get("prop", "flame")
        row = PUT[name]
        if self.count[name] >= row.most or self.fight and name not in CALMING:
            return
        loads = dict(self.objects, **self.rest.loads(got))
        if sum(loads.values()) > BYTES or self.polygons + row.polygons > POLYGONS:
            return
        if getattr(self, "on_" + row.how)(a, got, row):
            self.count[name] += 1
            self.objects, self.polygons = loads, self.polygons + row.polygons

    def near(self, a, reach, up=UP_MOST, wet=False, pit=False, got_to=False):
        """The cells nearest a thing's place in the game, at most `reach` from it and `up` over or under it: dry ones, or
        a pool's; a pit's too if `pit`; only those Link gets to if `got_to`"""
        f = self.f
        x, y, z = a["pos"]
        own = cell_of(x, z)
        i, j = self.d.shifted(f, own)
        out = []
        for m in range(-reach, reach + 1):
            for n in range(-reach, reach + 1):
                c = (i + m, j + n)
                if c not in f.h or (c in f.water) != wet or c in f.pit and not pit or got_to and c not in f.seen:
                    continue
                far = abs(f.h[c] - y)
                if up is not None and far > up and not wet:
                    continue
                out.append((max(abs(m), abs(n)) * 40 + far * (0.7 if up else 0) +
                            math.hypot(own[0] + m + 0.5 - x / CELL, own[1] + n + 0.5 - z / CELL), c))
        return [c for _, c in sorted(out)]

    def aside(self, cells):
        """Whether Link still gets everywhere with something solid on `cells`: past it, close by"""
        f = self.f
        round_ = {n for c in cells for n in square(c, 2) if n in f.seen and n not in f.solid and n not in cells and
                  n not in f.pads}
        sides = {n for c in cells if c in f.seen for n in near(c) if n in round_ and f.step(c, n)}
        if not sides:
            return True
        todo = [min(sides)]
        seen = set(todo)
        while todo:
            c = todo.pop()
            for n in near(c):
                if n in round_ and n not in seen and f.step(c, n):
                    seen.add(n)
                    todo.append(n)
        return sides <= seen

    def free(self, cells, row, over=False):
        """Whether what's as `row` says may stand on `cells`"""
        f = self.f
        return not (cells & self.kept or cells & self.tracks or row.hurts and cells & self.calm) and \
            (over or not row.stops or self.aside(cells))

    def level(self, c, cells):
        """Whether all the floor there is under `cells` is as high as c's: most of them, and dry"""
        f = self.f
        on = [n for n in cells if n in f.h]
        return 2 * len(on) > len(cells) and all(abs(f.h[n] - f.h[c]) <= STEP and n not in f.water and n not in f.pit
                                                for n in on)

    def take(self, cells, row):
        self.f.used |= cells
        self.kept |= cells
        if row.stops:
            self.f.solid |= cells

    def shore(self, c):
        """How high the dry floor nearest a cell is"""
        f = self.f
        for reach in range(1, 9):
            ys = [f.h[n] for n in square(c, reach) if n in f.seen and n not in f.water]
            if ys:
                return max(ys)
        return f.high()

    def add(self, got, c=None, pos=None, **more):
        """A prop put in: at a cell, or at a spot of its own"""
        thing = {"kind": "prop"}
        row = props.PROPS[got["prop"]]
        if "moves_on" in got and self.d.flags.get(got["moves_on"], got["moves_on"]) not in self.rest.set:
            # (nothing here sets it off: a lift goes by itself, a post stays up)
            got = {k: "still" if v == "rises" else v for k, v in got.items() if k != "moves_on"}
        for k, v in got.items():
            if k != "along":
                thing[k] = {"switch": self.d.flags.get(v, v)} if k in props.FLAGS else v
        for k in props.FLAGS:
            if k in row and k not in thing and row[k].get("needed") is True and \
                    row[k].get("only") in (None, got.get("variant")):
                thing[k] = {"switch": self.rest.spare()}
        if pos is not None:
            thing["pos"] = [round(v) for v in pos]
        self.f.puts.append((c, dict(thing, **more)))
        return True

    @staticmethod
    def turned(a):
        return {"yaw": int(a["yaw"]) % 360} if a.get("yaw") else {}

    # ------------------------------------------------------------------------------------- on the floor

    def on_floor(self, a, got, row):
        wide = wideness(got)
        for c in self.near(a, row.reach, got_to=True):
            cells = cover(c, wide)
            if self.level(c, cells) and self.free(cells & self.f.h.keys(), row):
                self.take(cells & self.f.h.keys(), row)
                return self.add(got, c, **self.turned(a))
        return False

    def on_flame(self, a, got, row):
        """A torch: the game's flames stand on a wall's or a stand's shape its own rooms have. One of another colour is
        the game's flame on a torch that isn't lit"""
        for c in self.near(a, row.reach, got_to=True):
            if self.free({c}, row):
                self.take({c}, row)
                colour = got["flame"]
                self.f.puts.append((c, {"kind": "torch", "lit": "lit" if colour == "orange" else "unlit"}))
                return colour == "orange" or self.add(prop("glow", variant=colour), c, **{"raise": FLAME_UP})
        return False

    def on_jet(self, a, got, row):
        """A jet of water: out of a pool, or the floor, where the ceiling's higher than it goes"""
        for c in self.near(a, row.reach, wet=True) + self.near(a, row.reach):
            if self.free({c}, row) and self.top - self.f.h[c] >= JET_UP + LINK_UNDER:
                self.take({c}, row)
                return self.add(got, c)
        return False

    def on_ring(self, a, got, row):
        """A ring of fire a switch puts out, round whatever's in it there: a flower, or nothing"""
        cells = cover((0, 0), wideness(got))
        if "gone_on" not in got or self.d.flags.get(got["gone_on"], got["gone_on"]) not in self.rest.set:
            return False
        for c in self.near(a, row.reach):
            here = {(c[0] + i, c[1] + j) for i, j in cells} & self.f.h.keys()
            if self.level(c, here) and self.free(here, row):
                self.take(here, row)
                self.kept.discard(c)
                return self.add(got, c)
        return False

    # ------------------------------------------------------------------------------------- on a wall, from the ceiling

    def on_wall(self, a, got, row):
        f, name = self.f, got["prop"]
        if name == "web" and got["variant"] == "floor":
            return self.on_pit(a, got)
        x, z = self.d.shifted(f, cell_of(a["pos"][0], a["pos"][2]))
        best = None
        for c in self.near(a, row.reach, up=None):
            up = 0 if name in TALL else 60 if name == "fire_eye" else \
                max(LINK_UNDER, min(int(a["pos"][1] - f.h[c]), 200, self.top - f.h[c] - 60))
            tall = TALL.get(name, up + 40)
            for dx, dz, yaw in BESIDE_WAYS:
                along = [(c[0] + k * dz, c[1] + k * dx) for k in ((-1, 0, 1) if name in BROAD else (0,))]
                if not all(n in f.h and n not in f.water and n not in f.pit and f.h[n] == f.h[c] and n not in f.flat and
                           n not in f.pads and (n, yaw) not in self.walls and self.wall((n[0] + dx, n[1] + dz), f.h[c], tall)
                           for n in along) or row.hurts and c in self.calm or c in f.gates:
                    continue
                cost = (max(abs(c[0] - x), abs(c[1] - z)) * 40 + abs(f.h[c] - a["pos"][1]) * 0.1 +
                        abs((yaw - int(a["yaw"] or 0) + 180) % 360 - 180) * 0.3, c, yaw)
                if best is None or cost < best[0]:
                    best = (cost, c, yaw, up, along)
        if best is None:
            return False
        _, c, yaw, up, along = best
        self.walls |= {(n, yaw) for n in along}
        return self.add(got, c, on="wall", yaw=yaw, **({} if name == "fire_eye" else {"raise": up}))

    def wall(self, n, y, tall):
        f = self.f
        return n not in f.h if self.top - y >= tall and n not in f.h else n in f.h and n not in f.pit and f.h[n] - y >= tall

    def on_pit(self, a, got):
        """A web over a hole Link would fall through: a pit as wide as it is"""
        f = self.f
        for c in self.near(a, 4, up=None, pit=True):
            hole = {(c[0] + i, c[1] + j) for i in range(4) for j in range(4)}
            if hole <= f.pit and not hole & self.hung:
                self.hung |= hole
                x, z = (c[0] + 2) * CELL, (c[1] + 2) * CELL
                return self.add(got, c, (x, self.shore(c), z), **{"raise": 0})
        return False

    def on_ceiling(self, a, got, row):
        f = self.f
        for c in self.near(a, row.reach, up=None, pit=True) + self.near(a, row.reach, up=None, wet=True):
            if c in self.hung or row.hurts and c in self.calm or c in f.pads:
                continue
            floor = self.shore(c) if c in f.pit else f.h[c]
            if a["pos"][1] <= floor or self.top - floor < roof(got):  # (under a bridge: not over it)
                continue
            got = dict(got)
            if "chain" in got:  # (as high over the floor as it is there: its chain is as long as the ceiling's high)
                under = a["pos"][1] - DEEP_MINE - LINK_MINE * got["chain"] - self.rest.under(f, a)
                got["chain"] = max(0, min(40, round((self.top - floor - DEEP_MINE - max(20, under)) / LINK_MINE)))
            self.hung.add(c)
            if c in f.pit:
                return self.add(got, c, (middle(c)[0], floor, middle(c)[1]))
            return self.add(got, c)
        return False

    # ------------------------------------------------------------------------------------- in the water

    def on_water(self, a, got, row):
        f, wide = self.f, row.wide
        for c in self.near(a, row.reach, wet=True):
            cells = cover(c, wide)
            if not cells & self.kept and not cells & self.tracks and all(n in f.water for n in cells):
                got = dict(got)
                if "chain" in got:
                    got["chain"] = max(0, min(got["chain"], int(f.water[c] - f.h[c] - 2 * STEP) // LINK_MINE))
                self.take(cells, row)
                return self.add(got, c)
        return False

    # ------------------------------------------------------------------------------------- over a hole, and along a path

    def hole(self, c, y):
        """Whether what's at height y is over nothing Link stands on there: a pit, a pool, or a floor he walks under it on"""
        f = self.f
        return c in f.h and (c in f.pit or f.water.get(c, f.h[c] + LIFT_DEEP + LINK_UNDER) <= y)

    def on_over(self, a, got, row):
        """What Link stands on over a hole, as high as the floor by it"""
        spans = got["prop"] == "spinning_flowers"
        for c in self.near(a, 1, up=None, pit=True) + self.near(a, 1, up=None, wet=True):
            y = self.shore(c)
            cells = {n for n in square(c, SPAN) if math.dist(n, c) <= SPAN} if spans else square(c, row.wide)
            if cells & self.hung or not all(self.hole(n, y) or spans and n not in self.f.h for n in cells):
                continue
            self.hung |= cells
            return self.add(got, c, (middle(c)[0], y - TOPS.get(got["prop"], 0), middle(c)[1]), **{"raise": 0})
        return False

    def path(self, got, level=False):
        """What it goes along in the game, as this floor has it: [(cell, height)] (`level`: all on one height)"""
        paths, out = self.f.room.read.get("paths") or (), []
        n = got["along"]["path"] if got.get("along") else len(paths)
        for x, y, z in paths[n] if n < len(paths) else ():
            p = self.d.shifted(self.f, cell_of(x, z)), 0 if level else y
            if out[-1:] != [p]:
                out.append(p)
        return out

    @staticmethod
    def stretch(points, joined):
        """The longest piece of a path [(cell, height)] whose cells are each `joined` to the next: its points, those it's
        cut at with them"""
        fine = []  # [(point, whether it's one of the path's)]
        for p, q in zip(points, points[1:]):
            n = max(abs(q[0][0] - p[0][0]), abs(q[0][1] - p[0][1]), 1)
            fine += [((tuple(math.floor(p[0][i] + 0.5 + (q[0][i] - p[0][i]) * k / n) for i in (0, 1)),
                       p[1] + (q[1] - p[1]) * k / n), k == 0) for k in range(n)]
        fine += [(p, True) for p in points[-1:]]
        best, run = (0, []), fine[:1]
        for p, q in zip(fine, fine[1:]):
            run = run + [q] if joined(p[0], q[0]) else [q]
            long = sum(math.dist(m[0], n[0]) + abs(m[1] - n[1]) / CELL for (m, _), (n, _) in zip(run, run[1:]))
            if long > best[0]:
                best = (long, run)
        run = best[1]
        run = [p for k, (p, own) in enumerate(run) if own or k in (0, len(run) - 1)]
        return run if all(joined(p, q) for p, q in zip(run, run[1:])) else []

    def on_ride(self, a, got, row):
        """A lift, or a boat, along as much of its path as is over a hole or on water here. More of them on the one path:
        the next goes the other way"""
        f, n = self.f, (got.get("along") or {}).get("path")
        points = self.path(got)
        boat = got["prop"] == "boat"
        if not points:
            return False

        def joined(p, q):
            cells = between(p[0], q[0])
            if boat:
                return all(m in f.water for c in cells for m in square(c, 1))
            low = min(p[1], q[1])
            return all(self.hole(c, low) for c in cells)

        run = self.stretch(points, joined)
        if len(run) < 2:
            return False
        whole = run == points
        before = self.count[(got["prop"], n)]
        if whole and got["along"]["round"] and len(run) > 2 and run[0][0] == run[-1][0]:
            run = run[:-1]
        if whole and got["along"]["round"] and len(run) > 2:
            at = got["along"]["from"] % len(run)
            run, round_ = run[at:] + run[:at], {"round": True}
        elif before < 2:
            run, round_ = run[::-1] if before else run, {}
        else:
            return False
        self.count[(got["prop"], n)] += 1
        spots = [(middle(c)[0], (f.h[c] if boat else y), middle(c)[1]) for c, y in run]
        self.tracks |= {c for p, q in zip(run, run[1:]) for c in between(p[0], q[0])} if boat else set()
        got = {k: v for k, v in got.items() if k != "round"}
        return self.add(got, run[0][0], spots[0], path=[[round(v) for v in p] for p in spots[1:]], **round_,
                        **({} if boat else {"raise": 0}))

    def on_roll(self, a, got, row):
        """A boulder, or a trap of blades, along as much of its way as is flat floor here with nothing on it"""
        f = self.f
        slides, blades = a.get("slides"), got["prop"] == "blade_trap"

        def good(c, y):
            return f.h.get(c) == y and c not in f.water and c not in f.pit and c not in self.kept and c not in self.calm

        round_ = {}
        if slides:
            run = []
            for c in self.near(a, 1):
                for yaw, ahead, back in slides:
                    dx, dz = BESIDE_YAW[round(yaw / 90) % 4]
                    ends = []
                    for sign, far in ((-1, back), (1, ahead)):
                        at = c
                        for _ in range(round(far / CELL)):
                            after = (at[0] + sign * dx, at[1] + sign * dz)
                            if not good(after, f.h[c]):
                                break
                            at = after
                        ends.append(at)
                    if good(c, f.h[c]) and (not run or math.dist(*ends) > math.dist(*run)):
                        run = ends
        else:
            points = self.path(got, level=True)
            run = self.stretch(points, lambda p, q: p[0] in f.h and all(good(c, f.h[p[0]]) for c in between(p[0], q[0])))
            if run != points:
                got = {k: v for k, v in got.items() if k != "breaks"}
            run, closed = [c for c, _ in run], run == points and got["along"]["round"] and "breaks" not in got
            if closed and len(run) > 2:
                if run[0] == run[-1]:
                    run.pop()
                if all(good(c, f.h[run[0]]) for c in between(run[-1], run[0])):
                    round_ = {"round": True}
        if blades and len(run) > 1:  # (straight on, along the room or across it)
            (i, j), (m, n) = run[0], run[1]
            run = [(i, j), (m, j) if abs(m - i) >= abs(n - j) else (i, n)]
        cells = {c for p, q in zip(run, run[1:]) for c in between(p, q)}
        if len(cells) < (3 if blades else 4) or not all(good(c, f.h[run[0]]) for c in cells):
            return False
        if not blades:
            wide = sum(all(f.h.get(n) == f.h[c] for n in near(c)) for c in cells)
            got = dict(got, size=got.get("size", "big") if wide >= 0.6 * len(cells) else "small")
        self.tracks |= cells
        got = {k: v for k, v in got.items() if k != "round"}
        return self.add(got, run[0], path=[list(c) for c in run[1:]], **round_)

    def on_swing(self, a, got, row):
        """A log, or a post, of spikes where it is, to and fro as it goes there: along the room, across it, or up"""
        f = self.f
        dx, dz = f.shift[0] * CELL, f.shift[1] * CELL
        paths, along = f.room.read.get("paths") or (), got.get("along")
        if along and along["path"] >= len(paths):
            return False
        p, *q = [[x + dx, y, z + dz] for x, y, z in (paths[along["path"]][:2] if along else [a["pos"]])]
        if q:
            k = max(range(3), key=lambda k: abs(q[0][k] - p[k]))
            q = [v if n != k else q[0][k] for n, v in enumerate(p)]
        cells = between(cell_of(p[0], p[2]), cell_of(q[0], q[2])) if q else {cell_of(p[0], p[2])}
        if not all(c in f.h and c not in f.pit and c not in self.calm and c not in self.kept for c in cells):
            return False
        ground = max(f.water.get(c, f.h[c]) for c in cells)
        low = min(p[1], q[1]) if q else p[1]
        by = 0 if -LOG_UP <= low - ground <= HOP else ground + LOG_UP - low
        self.tracks |= cells
        c = cell_of(p[0], p[2])
        return self.add(got, c, (p[0], p[1] + by, p[2]), **({"path": [[round(q[0]), round(q[1] + by), round(q[2])]]} if q else {}))


BESIDE_YAW = ((0, 1), (1, 0), (0, -1), (-1, 0))  # The way a yaw of 0, 90, 180 and 270 goes, in cells


# ---------------------------------------------------------------------------------------------------------------------
# A scene's


class Rest:
    def __init__(self, dungeon, rt, top):
        """`top`: a floor's ceiling's height"""
        self.d, self.rt, self.top = dungeon, rt, top
        # The switch flags something in it sets
        self.set = {n for f in dungeon.floors for n in f.sets | set(f.cleared) | set(f.enter)} | {
            n for _, n in dungeon.chains}
        self.spares = None

    def run(self, left):
        """`left`: [(floor, one of the game's actors there, what it is)], those that are none of the maker's own kinds"""
        self.named = {v for _, _, got in left for k, v in got.items() if k in props.FLAGS}
        order = {name: n for n, name in enumerate(PUT)}
        by = {f: [] for f in self.d.floors}
        for k, (f, a, got) in enumerate(left):
            by[f].append((order[got.get("prop", "flame")], k, a, got))
        for f, things in by.items():
            if not f.h or f.start is None:
                continue
            space = Space(self, f)
            for c, t in list(f.puts):
                ring = t.pop("_ring", None)
                if ring is not None:
                    space.count["fire_ring"] += 1
                    space.add(prop("fire_ring", size=ring["size"], gone_on=ring["flag"]), c)
            for _, _, a, got in sorted(things, key=lambda t: t[:2]):
                space.put(a, got)

    def loads(self, got):
        """{object: its bytes}: what a prop has its room load"""
        name = got.get("prop", "glow")
        row = props.PROPS[name]
        names = {self.rt.m["actor_objects"].get(row["actor"]), *(props.of(row, "objects", got.get("variant")) or ())}
        if "flame" in got:
            names.add("OBJECT_SYOKUDAI")
        return {n: self.rt.m["object_sizes"].get(n, 0) for n in names if n and n not in KEEPS}

    def spare(self):
        """A switch flag for what needs one and has none in the game"""
        if self.spares is None:
            self.spares = (n for n in VISIT if n not in self.named)
        return next(self.spares)

    @staticmethod
    def under(f, a):
        """How high the game's own floor under a thing is"""
        got = f.room.surface(cell_of(a["pos"][0], a["pos"][2]), a["pos"][1])
        return got[1] if got else f.low()
