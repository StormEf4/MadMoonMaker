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
"""

import struct

from ..base import Quiet, guard, need
from . import fight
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

APP_CALLS = ("tables",)


def numbers():
    """A boss's own menus and its numbers' ranges"""
    return dict(refuse=list(REFUSE), orders=list(ORDERS), phases_max=PHASES_MAX, phase_cards=PHASE_CARDS, fps=FPS,
                health=list(HEALTH), pause=list(PAUSE), walk=list(WALK))


def tables(S):
    """The editor's boss, creature and card views (web/editor/src/boss/): the menus and every number's range, from this
    part's own tables and the fighting kit's (parts/fight.py)"""
    return dict(fight.tables(S), **numbers())


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_BOSSES", "ModMakerBossRec")
    ctx.kinds["boss"] = put_boss
    cards = ctx.project.get("cards") or {}
    need(isinstance(cards, dict), "the project's \"cards\" are {name: card}", "cards", "cards-form")
    for name, card in cards.items():
        with guard("cards", name, topic="card"):
            check_card(ctx, card, f"card {name!r}")


def put_boss(ctx, item, where):
    rt = ctx.runtime
    if ctx.room is not None:  # (a room's boss is what clears it: an event or a chest may wait for that)
        ctx.puzzles_enemies.setdefault((ctx.scene.name, ctx.room.index), []).append("boss")
    where = f"{where}'s boss"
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
    refuse = item.get("refuse") or []
    need(isinstance(refuse, list) and all(r in REFUSE for r in refuse),
         f"{where}: what its fight refuses is a list of {', '.join(REFUSE)}", "refuse")
    refused = 0
    for r in refuse:
        refused |= rt.value(REFUSE[r])
    beaten = ctx.flag_bytes(reward["flag"], f"{where}'s reward flag", ["reward", "flag"])
    heart = ctx.flag_bytes(reward.get("heart"), f"{where}'s heart flag", ["reward", "heart"])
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
