"""
The boss part (the runtime's Boss_Maker, maker/runtime/parts/boss.py): a boss fought in a room, whose attacks are a deck
of cards. A room's
  {"kind": "boss", "pos": [x, y, z], "yaw": 180, "look": "gekko", "scale": 1.0, "health": 6,
   "title": "boss_title", "music": "NA_BGM_MINI_BOSS",
   "phases": [{"cards": ["rush", "spit"], "order": "turn", "pause": 40, "speed": 2.5},
              {"from": 0.5, "cards": ["quake", {"kind": "volley", "count": 5}], "order": "random"}],
   "refuse": ["heal"],
   "reward": {"flag": "boss_beaten", "heart": "heart_taken", "warp": {"scene": "keep", "spawn": 1}}}
as a record of MOD_MAKER_TABLE_BOSSES (ModMakerBossRec), the actor's params its index; its body and its cards are
parts/fight.py's, shared with the creatures: a card is a name of the project's "cards" or one written in place:
  "cards": {"rush": {"kind": "charge", "damage": 16, "speed": 14, "range": 700, "windup": 30, "recovery": 40},
            "quake": {"kind": "slam", "damage": 16, "speed": 9, "range": 500},
            "spit": {"kind": "volley", "damage": 8, "count": 5, "speed": 16, "range": 900},
            "call": {"kind": "summon", "creature": "stalchild", "count": 2, "range": 150},
            "hug": {"kind": "grab", "damage": 16, "speed": 12, "range": 400, "hold": 60, "grip": 1,
                    "finish": "throw"}}
- look: its body: a ready-made one's name (fighters.py: "gohma", "ganondorf", "odolwa", "gekko"...), any model with an
  animation for each thing it does (parts/fight.py), or "flame" (the kit's stand-in), the default; scale its size (1:
  the game's own, 0.25 to 4); "tough" what hurts it and what knocks it down (its body's by default);
- health: the blows it takes (a sword blow is one, whatever the sword: 1 to 200);
- phases: 1 to 4; each from a share of its health on ("from", the first 1.0, each after lower than the one before:
  0.5 is from half its health), with 1 to 6 cards dealt "turn" (in the order listed) or "random" (a shuffled deck:
  each card in it as many times as its weight, the whole deck dealt before any is dealt again), "pause" frames between
  them (10 to 200), "speed" how fast it goes between them and "move" how: "chase" (after Link, the default), "circle",
  "keep" (its distance), "flee" or "stay". A card's "weight" (1 to DECK_MAX, 1 by default) is how often it
  comes up in a phase dealt at random: its own key, or a phase's {"card": "rush", "weight": 3} for that phase; a
  random phase's weights add up to at most DECK_MAX (12). A phase dealt in turn deals each card once, in its order,
  whatever its weight;
- title: a message of the project's text (its box the title card's, as a scene's title), shown as its fight begins;
- music: a song of the game's by its NA_BGM_ name (null: none, the scene's own goes on);
- refuse: what Link may not use in its fight, from a fixed menu (REFUSE): "heal" (the red and blue potions, a fairy
  and every item of the project's that heals), "magic" (what restores magic), "masks" (every mask and transformation),
  "explosives" (bombs, bombchus, powder kegs). The kit's fight rules: a refused item greys on its C button and does
  nothing, for this fight only (before and after it, everything works);
- reward: "flag", set when it's beaten (a project flag: kept, beaten for good; for the cycle, back next cycle; what the
  project shows on that flag appears, a thing's "need"); "heart", a heart container until that flag is set (set as Link
  takes it); "warp", a blue warp out once it's beaten: true or "back" (back where Link came into the scene), or where
  it leads as an exit's "to" says ({"scene": a project scene, "spawn": n} or {"game": ENTRANCE_NAME, "spawn": n}).
A grab card ("kind": "grab") lunges at Link (its speed, its range how far at most) and takes hold of him as it touches
him; it holds him "hold" frames (20 to 150) and then throws him ("finish": "throw", the default) or crushes him
("crush") for its damage, unless he struggles free first: mashing A or B and turning the stick, against its "grip" (1
to 4: how much of his struggling it undoes each frame, of the 100 that free him: each press of A or B is 5 and the
stick turned round about 1 a frame, so at 1 a player mashing hard is free in about three seconds, at 4 hardly ever).
Its room's doors: a shutter with "lock": "clear" stays shut until it's beaten; any door is sealed while it fights.

Or a boss of the game's own (the runtime's Boss_Maker_Game, maker/runtime/parts/fights.py; makerkit/fights.py lists
them):
  {"kind": "boss", "fight": "odolwa", "pos": [x, y, z], "refuse": ["heal"], "reward": {...}}
its own actor, with its logic, cutscenes, title, music and health as in the game, a record of MOD_MAKER_TABLE_FIGHTS
(ModMakerGameFightRec): only where it is, what its fight refuses and its reward are the project's. One that works at one
place only (fights.py's "at") has its scene written moved over, so that it's there (moved.py): one of them to a scene.
- stands: a Wizrobe's: the 4 to STANDS_MAX places he comes up at, each a cell of the room or a [x, y, z] (STANDS round
  him by default);
- variant: which of its kinds it is, for one that has some (a pirate leader's "orange", "lavender" or "green"; a
  Wizrobe's "ice", "fire" or "fire_quiet", whose room's music goes on): the first by default;
- lost: where one that sends Link away when it beats him (a pirate leader) sends him, as an exit's "to" says (the
  scene's own first spawn by default).
A room has one of these, and no other boss: its fight is the whole room's.
"""

import math
import struct

from .. import fights
from ..base import MakerError, Quiet, guard, need, warn
from . import fight, link
from .fight import DECK_MAX, FINISHES, KINDS, LIMITS as CARD_LIMITS, check_card, deck_max  # noqa: F401 (the editor's)

# What a boss's fight may refuse: the ability registry's flags (the kit's fight rules' refuse), by the menu's names
REFUSE = {"heal": "MOD_CAN_HEAL", "magic": "MOD_CAN_RESTORE_MAGIC", "masks": "MOD_IS_MASK",
          "explosives": "MOD_CAN_EXPLODE"}
ORDERS = {"turn": "BOSS_MAKER_ORDER_TURN", "random": "BOSS_MAKER_ORDER_RANDOM"}
WAY_BACK = 0xFFFF  # ctx.entrance's "back" (makerkit/project.py)
PHASES_MAX = 4  # BOSS_MAKER_PHASES
PHASE_CARDS = 6  # BOSS_MAKER_PHASE_CARDS
NO_MUSIC = 0xFFFF  # NA_BGM_DISABLED
FPS = 20  # the game's frames a second
# A boss's health, and a phase's pause between cards (frames) and its walking speed: (default, least, most)
HEALTH = (8, 1, 200)
PAUSE = (40, 10, 200)
WALK = (2.5, 0.5, 8)

# A fight of the game's own: where round a Wizrobe his stands are (x, z), and how many he may have
STANDS = ((-240, -240), (240, -240), (-240, 240), (240, 240))
STANDS_MIN, STANDS_MAX = 4, 7  # (as the game's rooms have; the keeper brings in BOSS_MAKER_GAME_HELPERS at most)
# Where its blue warp and its heart container are, for one that's fought anywhere: the first of these round it with room
AROUND = [(round(d * math.sin(math.radians(a))), round(d * math.cos(math.radians(a))))
          for d in (150, 110, 200, 80) for a in range(0, 360, 45)]
ROUND_IT = [(round(math.sin(math.radians(a)), 3), round(math.cos(math.radians(a)), 3)) for a in range(0, 360, 45)]
# (ROUND_IT's sides, +z the first)
SIDES = ("south", "south-east", "east", "north-east", "north", "north-west", "west", "south-west")

APP_CALLS = ("tables",)


def numbers():
    """A boss's own menus and its numbers' ranges"""
    return dict(refuse=list(REFUSE), orders=list(ORDERS), phases_max=PHASES_MAX, phase_cards=PHASE_CARDS, fps=FPS,
                health=list(HEALTH), pause=list(PAUSE), walk=list(WALK))


def tables(S):
    """The editor's boss, creature and card views (web/editor/src/boss/): the menus and every number's range, from this
    part's own tables and the fighting kit's (parts/fight.py), and the game's own fights (none of an older runtime)"""
    return dict(fight.tables(S), **numbers(),
                fights=fights.table() if S.manifest.has("MOD_MAKER_TABLE_FIGHTS") else [])


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_BOSSES", "ModMakerBossRec")
    if ctx.runtime.has("MOD_MAKER_TABLE_FIGHTS"):
        ctx.declare("MOD_MAKER_TABLE_FIGHTS", "ModMakerGameFightRec")
        ctx.declare("MOD_MAKER_TABLE_HELPERS", "ModMakerHelperRec")
    ctx.kinds["boss"] = put_boss
    ctx.bosses = {}  # (a scene's name, a room's number): each of its bosses' "fight" (None: one of the project's own)
    cards = ctx.project.get("cards") or {}
    need(isinstance(cards, dict), "the project's \"cards\" are {name: card}", "cards", "cards-form")
    for name, card in cards.items():
        with guard("cards", name, topic="card"):
            check_card(ctx, card, f"card {name!r}")


def refused_by(ctx, item, where):
    """What a boss's fight refuses, as the ability registry's flags"""
    refuse = item.get("refuse") or []
    need(isinstance(refuse, list) and all(r in REFUSE for r in refuse),
         f"{where}: what its fight refuses is a list of {', '.join(REFUSE)}", "refuse")
    refused = 0
    for r in refuse:
        refused |= ctx.runtime.value(REFUSE[r])
    return refused


def reward_of(ctx, item, where):
    """A boss's reward: (its flag's bytes, its heart's, whether a blue warp's out, where that leads: an entrance, 0
    back)"""
    reward = item.get("reward") or {}
    need(isinstance(reward, dict) and reward.get("flag") is not None,
         f"{where}: its reward names the flag it sets when it's beaten (\"reward\": {{\"flag\": ...}})", "reward")
    warp = reward.get("warp", False)
    warp_to = 0
    if isinstance(warp, dict) or warp == "back":
        warp_to = ctx.entrance(warp, f"{where}'s blue warp", ["reward", "warp"])
        warp_to = 0 if warp_to == WAY_BACK else warp_to
    else:
        need(isinstance(warp, bool), f"{where}: its warp is true, false, \"back\" or where it leads "
                                     "({\"scene\": name, \"spawn\": n} or {\"game\": ENTRANCE_NAME, \"spawn\": n})",
             ["reward", "warp"])
    if warp is not False:
        ctx.at_run_time("ACTOR_DOOR_WARP1")  # (the meter's: what its reward spawns once it's beaten)
    if reward.get("heart") is not None:
        ctx.at_run_time("ACTOR_ITEM_B_HEART")
    beaten = ctx.flag_bytes(reward["flag"], f"{where}'s reward flag", ["reward", "flag"])
    heart = ctx.flag_bytes(reward.get("heart"), f"{where}'s heart flag", ["reward", "heart"])
    return beaten, heart, warp is not False, warp_to


def put_boss(ctx, item, where):
    rt = ctx.runtime
    where = f"{where}'s boss"
    if ctx.room is not None:  # (a room's boss is what clears it: an event or a chest may wait for that)
        ctx.puzzles_enemies.setdefault((ctx.scene.name, ctx.room.index), []).append("boss")
        here = ctx.bosses.setdefault((ctx.scene.name, ctx.room.index), [])
        here.append(item.get("fight"))
        need(len(here) == 1 or not any(here), f"{where}: a boss of the game's own has its room to itself, and there "
                                              "are two bosses here: put one of them in another room", "fight",
             "fight-alone")
    if item.get("fight") is not None:
        return put_fight(ctx, item, where)
    look = item.get("look", fight.FLAME)
    body = fight.Body(ctx, look, where)
    tough = fight.tough_of(ctx, item, look, where)
    scale = float(item.get("scale", 1.0))
    need(0.25 <= scale <= 4, f"{where}: its scale is 0.25 to 4", "scale")
    health = item.get("health", HEALTH[0])
    need(isinstance(health, int) and HEALTH[1] <= health <= HEALTH[2],
         f"{where}: its health is the blows it takes, {HEALTH[1]} to {HEALTH[2]}",
         "health")
    title = ctx.text.id(item["title"], f"{where}'s title", "title") if item.get("title") else 0
    if item.get("title"):
        msg = ctx.text.messages[item["title"]]
        need(msg.get("box", "title") == "title", f"{where}: its title {item['title']!r} is shown as a title card: its "
                                                 f"box is \"title\" (or none), not {msg.get('box')!r}", "title",
             "title-box")
        ctx.text.messages[item["title"]] = dict(msg, box="title")
    music = item.get("music", "NA_BGM_MINI_BOSS")
    music = NO_MUSIC if music is None else ctx.sequence(music, f"{where}'s music", "music")
    refused = refused_by(ctx, item, where)
    beaten, heart, warp, warp_to = reward_of(ctx, item, where)
    phases = item.get("phases")
    need(isinstance(phases, list) and 1 <= len(phases) <= PHASES_MAX, f"{where}: it has 1 to {PHASES_MAX} phases",
         "phases")
    rows = b""
    objects = list(body.extra.get("objects") or [])
    last = [1.01]
    bad = False
    for k, ph in enumerate(phases):
        with guard("phases", k, topic="phase") as g:
            rows += phase(ctx, k, ph, f"{where}, phase {k + 1}", last, body, objects)
        bad = bad or g.failed
    if bad:
        raise Quiet(f"{where}: its phases have problems")
    rows += bytes(8 * (PHASES_MAX - len(phases)))
    size = round(scale * body.spec.get("size", 1) * 100)
    rec = struct.pack(">HhhHHBB", body.index, max(1, min(0x7FFF, size)), health, title, music, 1 if warp else 0,
                      len(phases))
    rec += beaten + heart + rows + struct.pack(">IH", refused, warp_to) + tough
    index = ctx.record("MOD_MAKER_TABLE_BOSSES", rec)
    return rt.actor("ACTOR_BOSS_MAKER"), index, body.obj, {"objects": objects} if objects else {}


def phase(ctx, k, ph, pw, last, body, objects):
    """Phase k of a boss: its row of the boss's record (its cards records of their own); `last` [the share the phase
    before begins at], the share this one begins at put in its place"""
    rt = ctx.runtime
    need(isinstance(ph, dict), f"{pw}: a phase is {{\"cards\": [...], ...}}", code="phase-form")
    share = float(ph.get("from", 1.0 if k == 0 else 0))
    if k == 0:
        need(share == 1.0, f"{pw}: the first phase is from its whole health (\"from\": 1.0)", "from")
    else:
        need(0 < share < last[0], f"{pw}: it's from a share of its health lower than the phase before's "
                                  f"(\"from\": 0 to {last[0]:g}, not {share:g})", "from")
    last[0] = share
    order = ph.get("order", "turn")
    need(order in ORDERS, f"{pw}: its order is one of {', '.join(ORDERS)}", "order")
    cards = ph.get("cards")
    need(isinstance(cards, list) and 1 <= len(cards) <= PHASE_CARDS, f"{pw}: it has 1 to {PHASE_CARDS} cards", "cards")
    first, deck = fight.deal(ctx, cards, pw, body, objects)
    need(order != "random" or deck <= deck_max(ctx),
         f"{pw}: its cards' weights add up to {deck}; a phase dealt at random deals at most {deck_max(ctx)}", "cards",
         "deck-weights")
    pause = int(ph.get("pause", PAUSE[0]))
    need(PAUSE[1] <= pause <= PAUSE[2], f"{pw}: its pause between cards is {PAUSE[1]} to {PAUSE[2]} frames", "pause")
    speed = float(ph.get("speed", WALK[0]))
    need(WALK[1] <= speed <= WALK[2], f"{pw}: its walking speed is {WALK[1]} to {WALK[2]} units a frame", "speed")
    move = ph.get("move", "chase")
    need(move in fight.MOVES, f"{pw}: how it moves is one of {', '.join(fight.MOVES)}", "move")
    return struct.pack(">BBBBHBB", int(round(share * 100)), rt.value(ORDERS[order]), len(cards), pause, first,
                       int(round(speed * 10)), rt.value(fight.MOVES[move]))


# ---------------------------------------------------------------------------------------------------------------------
# The game's own fights


def put_fight(ctx, item, where):
    """A fight of the game's own: its keeper's record (ModMakerGameFightRec), its helpers' (ModMakerHelperRec), and the
    keeper where the boss stands, with the boss's own cutscene entry and all its room must load"""
    rt = ctx.runtime
    name = item["fight"]
    need(name in fights.FIGHTS if isinstance(name, str) else False,
         f"{where}: the fights of the game's own are {', '.join(fights.FIGHTS)}, not {name!r}", "fight")
    need(rt.has("MOD_MAKER_TABLE_FIGHTS"), f"{where}: the game's own fights need a newer runtime (build it again)",
         "fight", "runtime-old")
    row = fights.FIGHTS[name]
    other = sorted(k for k in OWN_ONLY if k in item) + sorted(k for k, of in ITS_OWN.items() if k in item and
                                                              of not in row)
    need(not other, f"{where}: {row['name']} fights as in the game: {other[0] if other else ''!r} is for "
                    f"{'a boss of your own' if other and other[0] in OWN_ONLY else 'another fight'}",
         other[0] if other else None, "fight-own")
    refused = refused_by(ctx, item, where)
    beaten, heart, warp, warp_to = reward_of(ctx, item, where)
    pos, entry = item["pos"], {"objects": [], "cs": fights.chain(row)}
    room = ctx.room
    if fights.fixed(row):
        at_its_place(ctx, item, row, where)
        entry.update(up=row["at"][1] - pos[1], yaw=row["at"][4])
        heart_pos, warp_pos = row["heart"], row["warp"]
    else:
        heart_pos, warp_pos = rewards_at(room, pos)
    room_for(ctx, item, row, pos, where)
    for_link(ctx, row, where)
    kinds = row.get("variants") or {None: ("", {})}
    kind = item.get("variant", next(iter(kinds)))
    need(kind in kinds, f"{where}: {row['name']} is one of {', '.join(k or '' for k in kinds)}, not {kind!r}", "variant")
    its_kind = kinds[kind][1]
    params, turn_z = its_kind.get("params", fights.params(row)), its_kind.get("turn", 0)
    if row.get("loses"):  # (its params' last six bits: which of the scene's exits it sends Link to)
        lost = item.get("lost", {"scene": ctx.scene.name, "spawn": 0})
        params |= ctx.scene.exit_number(lost, f"{where}, where Link is sent if he loses", "lost") - 1
    boss, its_objects = (row["actor"], row["objects"]) if "actor" in row else ocarinas(ctx, row, where)
    # What it's fought with, and what's there once it's beaten
    fought, after = (row.get(k, []) for k in ("helpers", "after"))
    things = fought + [h for h in after if h not in fought]
    names = {h[0]: h[0] if h[0].startswith("ACTOR_") else ctx.objects.creature(h[0], where, "fight")[0] for h in things}
    during, beaten_too = rt.value("BOSS_MAKER_GAME_HELPER_FIGHT"), rt.value("BOSS_MAKER_GAME_HELPER_BEATEN")
    helpers = [(rt.actor(names[h[0]]), *h[1:4], (during if h in fought else 0) | (beaten_too if h in after else 0))
               for h in things]
    # (what puts a heart container and a blue warp out at its end can only with their objects in the room)
    objects = its_objects + (REWARD_OBJECTS if row["end"] == "warp" else []) + \
        [h[4] for h in things if len(h) > 4]
    if "stands" in row:
        helpers += [(rt.actor(row["stands"]), 0, spot, (0, 0, 0), during) for spot in stands_of(item, room, pos, where)]
    first = 0
    for k, (actor, its, spot, turn, when) in enumerate(helpers):
        n = ctx.record("MOD_MAKER_TABLE_HELPERS", struct.pack(
            ">hH3h3hBx", actor, its & 0xFFFF, *(int(round(v)) for v in spot), *(binary(d) for d in turn), when))
        first = first if k else n
    flags = (rt.value("BOSS_MAKER_GAME_THERE") if row.get("there") else 0) | \
        (rt.value("BOSS_MAKER_GAME_GIANT") if row.get("giant") else 0) | \
        (rt.value("BOSS_MAKER_GAME_POOL") if "pool" in row else 0)
    seen = [rt.value(f) for f in row.get("seen", ())]
    own = row.get("own_lights", [])
    lights = 0xFFFFFFFF if own is True else sum(1 << n for n in own)
    scene, lit = (rt.scene_id(row["scene"]) if "scene" in row else 0, 0) if "actor" in row else \
        (0, ctx.objects.lights(row["scene"]))
    rec = struct.pack(">hHBBBBhBBHH", rt.actor(boss), params, rt.value(fights.ENDS[row["end"]]), flags,
                      *(seen + [0, 0])[:2], scene, 1 if warp else 0, len(helpers), first, warp_to)
    rec += beaten + heart + struct.pack(">II3h3hhH", refused, lights, *(int(round(v)) for v in heart_pos),
                                        *(int(round(v)) for v in warp_pos), turn_z, lit)
    index = ctx.record("MOD_MAKER_TABLE_FIGHTS", rec)
    for actor in [boss] + [names[h[0]] for h in things]:  # (the meter's: the keeper brings them in)
        ctx.at_run_time(actor)
    if "stands" in row:
        ctx.at_run_time(row["stands"], len(helpers))
    entry["objects"] = [o for k, o in enumerate(objects) if o not in objects[:k]]
    return rt.actor("ACTOR_BOSS_MAKER_GAME"), index, None, entry


def ocarinas(ctx, row, where):
    """(the actor's name, its objects) of one of Ocarina of Time's bosses, put into the project with all it brings in: its
    code, what it's fought with, and its music"""
    got = ctx.objects.creature(row["ocarina"], where, "fight")
    for song in row.get("songs", ()):
        ctx.objects.song_too(song)
    return got


REWARD_OBJECTS = ["OBJECT_WARP1", "OBJECT_GI_HEARTS"]
# What only a boss of the maker's own has
OWN_ONLY = {"look", "scale", "health", "title", "music", "phases", "tough"}
# What only some fights of the game's have, and what in a fight's row says so
ITS_OWN = {"stands": "stands", "variant": "variants", "lost": "loses"}


def binary(degrees):
    """An angle as the game has it, signed"""
    n = int(round(degrees * 0x10000 / 360)) & 0xFFFF
    return n - 0x10000 if n >= 0x8000 else n


def at_its_place(ctx, item, row, where):
    """A fight of a set place is there (its scene is written moved over for it): one of them to a scene"""
    x, _, z, floor, _ = row["at"]
    pos = item["pos"]
    stands = ctx.room.floor_at(pos[0], pos[2])
    if abs(pos[0] - x) <= 1 and abs(pos[2] - z) <= 1 and stands is not None and abs(stands - floor) <= 1:
        return
    move = next((m for n, m in ctx.moves.items() if ctx.scene is not None and
                 ctx.scene_numbers.get(ctx.scene.name) == n), None)
    need(move is None, f"{where}: {row['name']} and {fights.FIGHTS[move.fight]['name'] if move else ''} each fight at "
                       "a place of their own, and a scene has only one: put one of them in another scene", "fight",
         "fight-places")
    need(False, f"{where}: {row['name']} stands on his room's floor: give his cell, or a spot on a floor", "pos",
         "fight-floor")


def rewards_at(room, pos):
    """(Where a heart container is, where a blue warp is) for a fight that's fought anywhere: where the boss stood, and
    a little to a side of it on the same floor"""
    x, y, z = pos
    for dx, dz in AROUND if room is not None else ():
        floor = room.floor_at(x + dx, z + dz)
        if floor is not None and abs(floor - y) <= 30 and room.inside(x + dx, z + dz, 40):
            return (x, y, z), (x + dx, floor, z + dz)
    return (x, y, z), (x, y, z)


def stands_of(item, room, pos, where):
    """Where a Wizrobe's stands are: the project's ("stands"), or STANDS round him"""
    if item.get("stands") is not None:
        stands = item["stands"]
        need(isinstance(stands, (list, tuple)) and STANDS_MIN <= len(stands) <= STANDS_MAX,
             f"{where}: he has {STANDS_MIN} to {STANDS_MAX} stands, each a cell, [column, row], or a [x, y, z]",
             "stands")
        out = []
        for k, spot in enumerate(stands):
            if isinstance(spot, (list, tuple)) and len(spot) == 2:
                spot = room.spot(spot, f"{where}'s stand {k + 1}", ["stands", k])
            need(isinstance(spot, (list, tuple)) and len(spot) == 3 and
                 all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in spot) and
                 room.inside(spot[0], spot[2]), f"{where}: his stand {k + 1} is a cell of his room with a floor, "
                                                "[column, row], or a spot on one, [x, y, z]", ["stands", k])
            out.append(tuple(spot))
        return out
    out = []
    for near in (1, 0.75, 0.5):
        out = [(pos[0] + dx * near, room.floor_at(pos[0] + dx * near, pos[2] + dz * near), pos[2] + dz * near)
               for dx, dz in STANDS if room.inside(pos[0] + dx * near, pos[2] + dz * near, 40)]
        if len(out) == len(STANDS):
            return out
    raise MakerError(f"{where}: he needs room for {len(STANDS)} stands round him, {abs(STANDS[0][0])} off each way: "
                     "move him to the middle of a wider room, or say where they are (\"stands\")", "cell", "fight-room")


def for_link(ctx, row, where):
    """What a fight can't be beaten without, said when nothing in the project gives Link it: a warning. (A game that
    begins as the game does brings him in with what he has found there)"""
    if ctx.project.get("begin", "game") == "game":
        return
    has = link.gives(ctx)
    for would_do in row.get("needs", ()):
        if not has.intersection(would_do):
            thing = "the Mirror Shield" if would_do[0] == "mirror_shield" else f"the {link.THING[would_do[0]][1]}"
            warn(f"{where}: {row['name']} can't be beaten without {thing}, and nothing in this project gives Link "
                 "that: have him begin with it (\"What Link begins with\"), or put it in a chest", "fight",
                 "fight-needs")


def room_for(ctx, item, row, pos, where):
    """What a fight needs of its room, said when it hasn't it: a warning (it may still be fun)"""
    room, name = ctx.room, row["name"]
    if room is None:
        return
    if row.get("sky") and not (ctx.scene.outdoor and ctx.scene.kind != "dungeon"):
        warn(f"{where}: {name} fights in the open, in a sandstorm, and this scene has no sky: have it outdoors, and "
             "not a dungeon, and it has both", "fight", "fight-sky")
    x, z = pos[0], pos[2]
    if room.h < row["tall"]:
        warn(f"{where}: {name}'s fight goes {row['tall']} high, and this room is {room.h:g}: it may go through the "
             "ceiling", "fight", "fight-low")
    reach = 0 if item.get("stands") is not None else row["reach"]  # (stands of the project's own say where he goes)
    mx, mz = (x + row["middle"][0] - row["at"][0], z + row["middle"][1] - row["at"][2]) if "middle" in row else (x, z)
    short = [side for side, (sx, sz) in zip(SIDES, ROUND_IT)
             if not room.inside(mx + sx * reach * 0.95, mz + sz * reach * 0.95)]
    if short:
        out = f"{reach} out from {f'({mx:g}, {mz:g})' if 'middle' in row else 'where it stands'}"
        warn(f"{where}: {name}'s fight goes {out}, and there's no floor that far to its "
             f"{' or its '.join(short[:3])}: a bigger room suits it", "fight", "fight-narrow")
    spots, text = row.get("shape", ((), ""))
    for sx, sz, *what in spots:
        at_ = room.grid.find(sx, sz)
        cell = room.grid.cells.get(at_) if at_ else None
        if what == ["water"]:
            fits = cell is not None and cell.water is not None
        else:
            floor = room.floor_at(sx, sz)
            fits = floor is not None and what[0] <= floor <= what[1]
        if not fits:
            warn(f"{where}: {name}'s fight is made for a room of its own shape: {text}. This one hasn't it all: bring "
                 "its own room in, and nothing's missing", "fight", "fight-shape")
            return
