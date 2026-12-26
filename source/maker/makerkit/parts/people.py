"""
The people part (the runtime's En_Maker_Person, maker/runtime/parts/people.py): people and signposts a room's "put"
list can have, with their talks, hours and shops, as records of MOD_MAKER_TABLE_PEOPLE, _TALKS, _HOURS and _SHOPS (the
actor's params its record's index).

  {"kind": "person", "pos": [x, y, z], "yaw": 0, "look": "man", "scale": 1.0, "range": 80,
   "talk": [NODE, ...] or "a talk's name",     what it says (its own, or one of the project's "talks", by name)
   "hours": [HOURS, ...],                      when (and where) it's here: none, always
   "shop": SHOP}                               what it sells across its counter
  {"kind": "sign", "pos": [x, y, z], "yaw": 0, "text": MESSAGE}    a signpost, read with A (or a "talk" of its own)

A person stands as its look does in the game, or does a move of the maker's own, over and over: "act": {"name": "wave",
"seconds": 3, "keys": [{"at": 0, "bends": {...}}, ...], "exact": true}, its keys a cutscene's pose clip's (cutscenes.py:
stances, eased from one to the next; "seconds" once round; "exact": its stances whole, not bent from how it stands). It
stops to talk, and while its hours walk it. (The editor has 190 ready: web/editor/src/cutscenes/moves.js.)

A person's look may be any of the game's models instead: "model" and "model_look" (models.py), a statue or a chest as
well as a person; "turns": false keeps it from turning to Link.
Looks (LOOKS): man, woman, child, old_woman, goron, zora, deku, scholar: the game's own people, each its object put in
the room's object list. A sign's look is the game's signpost; its message is best a "sign" box.

A talk is a list of nodes, the first its start. A node's "next", "then", "else" and "choices" name another node, by its
"name" or its place in the list; "end" or none ends the talk:
  {"say": MESSAGE, "next": NODE}                          a box
  {"ask": MESSAGE, "choices": [NODE, NODE, (NODE)]}        a question: its message's {two-choice} or {three-choice}
  {"if": FLAG, "then": NODE, "else": NODE}                a flag set, or not (a project flag's name, {"switch": n}...)
  {"give": ITEM, "next": NODE}                           an item given, held up (ITEM below)
  {"pay": n, "then": NODE, "else": NODE}                  n rupees taken ("else": too few)
  {"rupees": n, "next": NODE}                             n rupees given
  {"heal": n, "next": NODE}                               health given: 16 a heart, or "full"
  {"set": FLAG, "next": NODE}, {"clear": FLAG, ...}       a flag set or cleared
  {"shop": true}                                          its shop's welcome (a person with a "shop")
A "say" or "ask" may have "do": a list of actions ({"rupees": n}, {"heal": n}, {"set": FLAG}, {"clear": FLAG},
{"give": ITEM}) done before its box. Every way from the start through its ifs comes to something said first (a
person begins a talk with a box). Messages are the project's "text" (makerkit/text.py).

Hours: [{"from": "6:00", "to": "18:00", "days": [1, 2, 3], "at": [x, y, z], "walk": [[x, y, z], ...], "when": FLAG}]:
the first stretch that holds is where it is, and with none it's away (not drawn, no talk). "from" up to "to" (across
midnight when "to" is earlier; the same: all day); "days" of the three (all by default); "at" a spot to stand at, or
"walk" two to four points walked from the first at "from" to the last at "to" (neither: where it's put); "when" only
while a flag is set.

Shop: {"items": [{"item": ITEM, "price": n, "text": MESSAGE, "once": FLAG}], "welcome": MESSAGE, "no_room": MESSAGE,
"no_money": MESSAGE, "thanks": MESSAGE, "sold_out": MESSAGE}: up to MODSHOP_STOCK_MAX items, each with its own box (a
{three-choice} box: buy, something else, no thanks, in that order), sold once if it has a "once" flag (set as it's
sold); the shop's own boxes are the part's plain words unless the project names its own. Its talk starts at its
welcome unless it has a talk of its own (whose {"shop": true} goes there). The items on offer stand on its counter: a
game item as its get-item model (the game's get-item table's object and draw id, the runtime's manifest:
EN_MAKER_PERSON_GIVE_OBJECT_<GI> and _GID_<GI>), one of the project's as its icon (the item registry's, which draws two
of the project's icons a frame outside the pause menu: a third on view is left off while two are drawn). Link can't
buy one of the project's items he has (the registry gives one of each).

An ITEM is one of the game's items by its GI_ name (GIVES, the runtime's manifest: held up with its fanfare and the
game's own words), or one of the project's own "items" by its id or name (the items part's: held up by the give kit,
its box the item's "about", and his from then on, the item registry's saved state), as {"give": "berry"} or a shop's
{"item": "berry", ...}.
"""

import struct

from ..base import MakerError, Quiet, at, guard, need
from . import items as items_part, models

LOOKS = ["man", "woman", "child", "old_woman", "goron", "zora", "deku", "scholar"]
ACT_KEYS_MAX = 120  # A move's, once round (cutscenes.py's clips have more)
NODE_KINDS = ("say", "ask", "if", "give", "pay", "rupees", "heal", "set", "clear", "shop")
ACTIONS = ("rupees", "heal", "set", "clear", "give")
SHOP_TEXTS = (("welcome", "Welcome! Have a look at what\nI've got for sale."),
              ("no_room", "Oh, you can't carry any more of\nthat, I'm afraid."),
              ("no_money", "You haven't got enough Rupees\nfor that, I'm afraid."),
              ("thanks", "Thank you! Come again!"),
              ("sold_out", "I'm all sold out! Come back some\nother time."))
FULL_HEAL = 20 * 16
DONE = 0xFF


def signed(v):
    """A number of the manifest's (read as a u32) as the signed one it is (GID_NONE is -1)"""
    return v - (1 << 32) if v >= 1 << 31 else v


class People:
    """The part's state in a project being written: the talks already written (a shared talk is written once)"""

    def __init__(self):
        self.talks = {}
        self.acts = {}  # {(its keys' records, its frames): its first record}, a move done by several written once
        self.shop_texts = {}


def prepare(ctx):
    for table, rec in (("PEOPLE", "ModMakerPersonRec"), ("TALKS", "ModMakerTalkRec"), ("HOURS", "ModMakerHoursRec"),
                       ("SHOPS", "ModMakerShopRec")):
        ctx.declare(f"MOD_MAKER_TABLE_{table}", rec)
    if ctx.runtime.has("MOD_MAKER_TABLE_POSE_KEYS"):  # (a move's keys: the cutscenes' table)
        ctx.declare("MOD_MAKER_TABLE_POSE_KEYS", "ModMakerPoseKeyRec")
    ctx.people = People()
    ctx.kinds["person"] = put_person
    ctx.kinds["sign"] = put_sign


def put_person(ctx, item, where):
    if item.get("model") is not None:
        need("look" not in item, f"{where}: a person has a look or a model, not both", "model")
        return person(ctx, item, where, "MODEL")
    look = item.get("look", "man")
    need(look in LOOKS, f"{where}: a person's look is one of {', '.join(LOOKS)}", "look")
    return person(ctx, item, where, look.upper())


def put_sign(ctx, item, where):
    need("look" not in item, f"{where}: a sign has the signpost's look", "look")
    if "talk" not in item:
        need(isinstance(item.get("text"), str), f"{where}: a sign has its \"text\" (a message's name)", "text")
        item = dict(item, talk=[{"say": item["text"]}])
        talk_key = "text"
    else:
        talk_key = "talk"
    need("shop" not in item and "hours" not in item, f"{where}: a sign has no shop or hours",
         "shop" if "shop" in item else "hours")
    return person(ctx, item, where, "SIGN", talk_key)


def person(ctx, item, where, look, talk_key="talk"):
    """A person's record (and its talk's, hours' and shop's); `talk_key` where its talk is (a sign's text is one)"""
    rt = ctx.runtime
    scale = int(round(float(item.get("scale", 1.0)) * 100))
    need(10 <= scale <= 1000, f"{where}: a person's scale is 0.1 to 10", "scale")
    rng = int(item.get("range", 0))
    need(0 <= rng <= 1000, f"{where}: its talk's range is 0 (the usual) to 1000", "range")
    shop = item.get("shop")
    with at("shop"):
        stock_first, stock, texts = write_shop(ctx, shop, where) if shop is not None else (0, 0, [0] * 5)
    talk = item.get("talk")
    if talk is None:
        talk_first, talk_count = 0, 0
    elif isinstance(talk, str):
        talks = ctx.project.get("talks") or {}
        need(isinstance(talks, dict) and talk in talks, f"{where}: there's no talk called {talk!r} in the project's "
                                                        "\"talks\"", "talk", "talk-unknown")
        key = (talk, bool(stock))
        if key not in ctx.people.talks:
            # (a shared talk's problems are its own, where it's written in the project's "talks")
            ctx.people.talks[key] = None
            with guard(path=["talks", talk], topic="talk"):
                ctx.people.talks[key] = write_talk(ctx, talks[talk], f"talk {talk!r}", bool(stock))
        need(ctx.people.talks[key] is not None, f"{where}: its talk {talk!r} has problems of its own", "talk",
             "talk-bad")
        talk_first, talk_count = ctx.people.talks[key]
    else:
        with at(talk_key, topic="talk"):
            talk_first, talk_count = write_talk(ctx, talk, f"{where}'s talk", bool(stock))
    with at("hours", topic="hours"):
        hours_first, hours = write_hours(ctx, item.get("hours"), where)
    model, obj, entry = 0, None, {}
    if look == "MODEL":
        model, _, obj, entry = models.put_model(ctx, item, where)
    else:
        obj = rt.value(f"EN_MAKER_PERSON_OBJECT_{look}")
    act_first, act_count, act_frames = 0, 0, 0
    if item.get("act") is not None:
        need(look not in ("MODEL", "SIGN"), f"{where}: only one of the maker's own people (its look) does a move: a model "
             "plays its own animations", "act")
        with at("act"):
            act_first, act_count, act_frames = write_act(ctx, item["act"], f"{where}'s move")
    rec = struct.pack(">BBHHBBHh5HHHBBHh", rt.value(f"EN_MAKER_PERSON_LOOK_{look}"), talk_count, talk_first,
                      hours_first, hours, stock, stock_first, scale, *texts, rng, model,
                      0 if item.get("turns", True) else 1, act_count, act_first, act_frames)
    index = ctx.record("MOD_MAKER_TABLE_PEOPLE", rec)
    return rt.actor("ACTOR_EN_MAKER_PERSON"), index, obj, entry


class _Eases:
    """What cutscenes.pose_key asks of a cutscene being written"""

    def __init__(self, rt):
        self.rt = rt

    def v(self, name):
        return self.rt.value(f"EN_MAKER_CUTSCENE_{name}")


def write_act(ctx, act, where):
    """(its keys' first record, how many, its frames once round) of a move someone does as they stand; one the project
    has already is the same records"""
    from . import cutscenes
    rt = ctx.runtime
    need(rt.has("offsetof(EnMakerPerson, actFrame)"), f"{where}: this runtime's people only stand (build it again)", code="runtime-old")
    need(isinstance(act, dict) and set(act) <= {"name", "seconds", "keys", "exact"},
         f"{where} is {{\"name\", \"seconds\", \"keys\", \"exact\"}}", code="act-form")
    keys = act.get("keys")
    need(isinstance(keys, list) and 1 <= len(keys) <= ACT_KEYS_MAX,
         f"{where} has 1 to {ACT_KEYS_MAX} keys: [{{\"at\": seconds, \"bends\": {{...}}}}, ...]", "keys", "pose-keys")
    length = cutscenes.frames(act.get("seconds", 2), where, "seconds", 0.05, 60)
    recs, last = [], -1
    for k, key in enumerate(keys):
        with at("keys", k):
            loose = not (isinstance(key, dict) and key.get("bends"))  # (as it stands: nothing to be exact about)
            rec, frame, _ = cutscenes.pose_key(_Eases(rt), key, length,
                                               rt.value("MODPOSE_STRAIGHT") if act.get("exact") and not loose else 0,
                                               f"{where}, key {k}")
            need(frame > last, f"{where}, key {k}: a key comes after the one before it", "at", "pose-keys")
            need(k or frame == 0, f"{where}: its first key is at 0 seconds", "at", "pose-keys")
            recs.append(rec)
            last = frame
    made = (tuple(recs), length)
    if made not in ctx.people.acts:
        first = ctx.record("MOD_MAKER_TABLE_POSE_KEYS", recs[0])
        for rec in recs[1:]:
            ctx.record("MOD_MAKER_TABLE_POSE_KEYS", rec)
        need(first + len(recs) <= 0xFFFF, f"{where}: the project has more than 65535 pose keys", "keys", "too-many-keys")
        ctx.people.acts[made] = first
    return ctx.people.acts[made], len(recs), length


# ----------------------------------------------------------------------------------------------------------- talks

def message(ctx, name, where, key=None):
    need(isinstance(name, str), f"{where}: a message is named by its name in the project's \"text\"", key,
         "message-unknown")
    return ctx.text.id(name, where, key)


def choices_of(ctx, name):
    msg = ctx.text.messages.get(name)
    text = msg.get("text", "") if isinstance(msg, dict) else (msg or "")
    return 2 if "{two-choice}" in text else 3 if "{three-choice}" in text else 0


def item_id(ctx, name, where, key=None):
    """(the game's id, its "got it" box) of an ITEM: one of the game's by its GI_ name (its box the game's own: 0), or
    one of the project's own items by its id or name (the items part's: its id ITEM_MOD_MAKER_<slot>, its box its
    "about", 0 for none)"""
    rt = ctx.runtime
    if isinstance(name, str) and name.startswith("GI_"):
        need(rt.has(name) and name != "GI_MAX", f"{where}: {name!r} isn't one of the game's items a person can give "
                                                "(the GI_ names the runtime has: GI_RUPEE_RED, GI_HEART_PIECE...)", key,
             "gi-unknown")
        return rt.value(name), 0
    own = items_part.slots(ctx) if rt.has("ITEM_MOD_MAKER_0") else {}
    need(isinstance(name, str) and name in own,
         f"{where}: {name!r} isn't an item a person can give: one of the game's by its GI_ name (GI_RUPEE_RED, "
         "GI_HEART_PIECE...) or one of the project's \"items\" by its id or name" +
         (f" ({', '.join(sorted(own))})" if own else " (it has none)"), key, "item-unknown")
    about = ctx.item_about.get(own[name], 0) if hasattr(ctx, "item_about") else 0
    return items_part.item_id(ctx, name, where, key), about


def counter_model(ctx, name):
    """(object, draw id) of an ITEM's model on a shop's counter: a game item's get-item model (the runtime's manifest,
    from the game's get-item table), none for one of the project's (its icon is drawn)"""
    rt = ctx.runtime
    none = signed(rt.value("GID_NONE"))
    if not name.startswith("GI_") or not rt.has(f"EN_MAKER_PERSON_GIVE_OBJECT_{name}"):
        return 0, none
    return rt.value(f"EN_MAKER_PERSON_GIVE_OBJECT_{name}"), signed(rt.value(f"EN_MAKER_PERSON_GIVE_GID_{name}"))


def amount(value, top, where, what, key=None):
    need(isinstance(value, int) and 0 < value <= top, f"{where}: {what} is 1 to {top}", key)
    return value


def write_talk(ctx, nodes, where, has_shop):
    """A talk's nodes as records of MOD_MAKER_TABLE_TALKS: (its first record, its count). Each node's problems are
    found (the path the talk's, a node's its place in it), and a talk with any is written no further"""
    rt = ctx.runtime
    do = {k: rt.value(f"EN_MAKER_PERSON_DO_{k.upper()}") for k in ("end",) + NODE_KINDS}
    need(isinstance(nodes, list) and nodes, f"{where}: a talk is a list of nodes, the first its start", code="talk-form")
    names = {}
    for i, node in enumerate(nodes):
        need(isinstance(node, dict), f"{where}, node {i}: a node is {{\"say\": ...}}, {{\"ask\": ...}}, {{\"if\": ...}}...",
             i, "talk-node")
        if "name" in node:
            need(node["name"] not in names, f"{where}: two nodes are called {node['name']!r}", [i, "name"])
            names[node["name"]] = i
    # Each node as its lines: its actions ("do") first, each going on to the next, then the node itself
    lines = []   # [kind, [next refs: ("line", n, keys) | ("node", ref, keys)], text, item, amount, flag]
    first = []
    bad = False
    for i, node in enumerate(nodes):
        first.append(len(lines))
        with guard(i) as g:
            lines += node_lines(ctx, node, i, f"{where}, node {node.get('name', i)}", len(lines), has_shop)
        bad = bad or g.failed
    if bad:
        raise Quiet(f"{where}: its nodes have problems")
    count = len(lines)
    need(count <= rt.value("EN_MAKER_PERSON_TALK_MAX"), f"{where}: {count} lines (its nodes and their actions), more "
                                                        f"than a person's {rt.value('EN_MAKER_PERSON_TALK_MAX')}",
         code="talk-long")

    def target(ref, at):
        kind, v, keys = ref
        if kind == "line":
            return v if v < count else DONE
        if v is None or v == "end":
            return DONE
        if isinstance(v, str):
            need(v in names, f"{at}: there's no node called {v!r}", keys, "node-unknown")
            return first[names[v]]
        need(isinstance(v, int) and 0 <= v < len(nodes), f"{at}: node {v!r} isn't one of the talk's", keys,
             "node-unknown")
        return first[v]

    out = []
    for n, (kind, refs, text, item, amt, flag) in enumerate(lines):
        nxt = [target(r, f"{where}, line {n}") for r in refs] + [DONE] * (3 - len(refs))
        fk, fid = flag if flag else (rt.value("MOD_FLAG_NONE"), 0)
        out.append(struct.pack(">B3BHhh2xBxH", do[kind], *nxt, text, item, amt, fk, fid))
        lines[n].append(nxt)
    check_start(lines, where)
    first_rec = len(ctx.tables[rt.value("MOD_MAKER_TABLE_TALKS")][1])
    for rec in out:
        ctx.record("MOD_MAKER_TABLE_TALKS", rec)
    return first_rec, count


def node_lines(ctx, node, i, at, start, has_shop):
    """Node i's lines (its actions, then itself), the first at line `start` of the talk"""
    rt = ctx.runtime
    kinds = [k for k in NODE_KINDS if k in node]
    need(len(kinds) == 1, f"{at}: a node is one of {', '.join(NODE_KINDS)} (it has {', '.join(kinds) or 'none'})",
         code="talk-node")
    kind = kinds[0]
    lines = []
    acts = node.get("do") or []
    need(isinstance(acts, list), f"{at}: its \"do\" is a list of actions", "do")
    need(not acts or kind in ("say", "ask"), f"{at}: only a say or an ask has \"do\" (an action is a node itself)", "do")
    for a, act in enumerate(acts):
        need(isinstance(act, dict) and len(act) == 1 and next(iter(act)) in ACTIONS,
             f"{at}, its action {a}: an action is one of {', '.join(ACTIONS)}, as {{\"rupees\": 20}}", ["do", a])
        (k, v), = act.items()
        lines.append(action(ctx, k, v, f"{at}, its action {a}", [("line", start + len(lines) + 1, None)],
                            ["do", a, k]))
    if kind in ("say", "ask"):
        text = message(ctx, node[kind], at, kind)
        if kind == "ask":
            n = choices_of(ctx, node["ask"])
            need(n in (2, 3), f"{at}: an ask's message has {{two-choice}} or {{three-choice}} (message "
                              f"{node['ask']!r} has neither)", "ask", "ask-choices")
            ch = node.get("choices")
            need(isinstance(ch, list) and len(ch) == n, f"{at}: its message has {n} choices: \"choices\" names "
                                                       f"{n} nodes", "choices", "ask-choices")
            lines.append(["ask", [("node", c, [i, "choices", j]) for j, c in enumerate(ch)], text, 0, 0, None])
        else:
            lines.append(["say", [("node", node.get("next"), [i, "next"])], text, 0, 0, None])
    elif kind == "if":
        flag = ctx.flag(node["if"], at, "if")
        need(flag[0] != rt.value("MOD_FLAG_NONE"), f"{at}: an if names a flag", "if")
        lines.append(["if", [("node", node.get("then"), [i, "then"]), ("node", node.get("else"), [i, "else"])],
                      0, 0, 0, flag])
    elif kind == "pay":
        lines.append(["pay", [("node", node.get("then"), [i, "then"]), ("node", node.get("else"), [i, "else"])], 0, 0,
                      amount(node["pay"], rt.value("EN_MAKER_PERSON_RUPEES_MAX"), at, "a pay's rupees", "pay"), None])
    elif kind == "shop":
        need(has_shop, f"{at}: {{\"shop\": true}} goes to the person's shop, and it has none", "shop", "shop-none")
        lines.append(["shop", [], 0, 0, 0, None])
    else:
        lines.append(action(ctx, kind, node[kind], at, [("node", node.get("next"), [i, "next"])], kind))
    return lines


def action(ctx, kind, value, at, nxt, key=None):
    rt = ctx.runtime
    if kind == "rupees":
        return ["rupees", nxt, 0, 0, amount(value, rt.value("EN_MAKER_PERSON_RUPEES_MAX"), at, "rupees given", key),
                None]
    if kind == "heal":
        hp = FULL_HEAL if value == "full" else amount(value, FULL_HEAL, at, "a heal (16 a heart)", key)
        return ["heal", nxt, 0, 0, hp, None]
    if kind == "give":
        gid, got = item_id(ctx, value, at, key)
        return ["give", nxt, got, gid, 0, None]
    flag = ctx.flag(value, at, key)
    need(flag[0] != rt.value("MOD_FLAG_NONE"), f"{at}: a {kind} names a flag", key)
    return [kind, nxt, 0, 0, 0, flag]


def check_start(lines, where):
    """Every way from the start through its ifs comes to a box (or the shop's welcome): the kit begins a talk only with
    one"""
    seen = set()

    def walk(n):
        if n == DONE or n in seen:
            return
        seen.add(n)
        kind, nxt = lines[n][0], lines[n][6]
        if kind == "if":
            walk(nxt[0])
            walk(nxt[1])
        elif kind not in ("say", "ask", "shop"):
            raise MakerError(f"{where}: its start comes to a {kind} before anything's said: a talk begins with a "
                             "\"say\" or an \"ask\" (put an action in its \"do\")", 0, "talk-start")

    walk(0)


# ----------------------------------------------------------------------------------------------------------- hours

def clock(value, where, key=None):
    """"H:MM" as the game's CLOCK_TIME(h, m)"""
    need(isinstance(value, str) and ":" in value, f"{where}: a time is \"H:MM\" (\"6:00\", \"18:30\")", key, "time")
    h, _, m = value.partition(":")
    need(h.isdigit() and m.isdigit() and 0 <= int(h) <= 24 and 0 <= int(m) < 60, f"{where}: {value!r} isn't a time "
                                                                                 "of day", key, "time")
    return (int(h) * 60 + int(m)) * 0x10000 // (24 * 60) & 0xFFFF


def write_hours(ctx, hours, where):
    rt = ctx.runtime
    if not hours:
        return 0, 0
    need(isinstance(hours, list) and len(hours) <= rt.value("EN_MAKER_PERSON_HOURS_MAX"),
         f"{where}: its hours are a list of at most {rt.value('EN_MAKER_PERSON_HOURS_MAX')} stretches")
    first = len(ctx.tables[rt.value("MOD_MAKER_TABLE_HOURS")][1])
    for i, h in enumerate(hours):
        with guard(i):
            ctx.record("MOD_MAKER_TABLE_HOURS", stretch(ctx, h, f"{where}, its hours {i}"))
    return first, len(hours)


def stretch(ctx, h, at):
    """A stretch of a person's hours: its record"""
    rt = ctx.runtime
    room = ctx.room
    need(isinstance(h, dict), f"{at}: a stretch is {{\"from\": \"6:00\", \"to\": \"18:00\", ...}}")
    days = h.get("days", [1, 2, 3])
    need(isinstance(days, list) and days and all(d in (1, 2, 3) for d in days), f"{at}: its days are some of "
                                                                                "[1, 2, 3]", "days")
    bits = 0 if set(days) == {1, 2, 3} else sum(rt.value(f"MODSCHEDULE_DAY_{d}") for d in set(days))
    need(not ("at" in h and "walk" in h), f"{at}: it stands \"at\" a spot or \"walk\"s, not both", "walk")
    points = [h["at"]] if "at" in h else list(h.get("walk") or [])
    if "walk" in h:
        need(2 <= len(points) <= rt.value("EN_MAKER_PERSON_POINTS"),
             f"{at}: a walk is 2 to {rt.value('EN_MAKER_PERSON_POINTS')} points", "walk")
    for k, p in enumerate(points):
        key = "at" if "at" in h else ["walk", k]
        need(isinstance(p, (list, tuple)) and len(p) == 3, f"{at}: a point is [x, y, z]", key)
        if room is not None:
            need(room.inside(p[0], p[2]), f"{at}: point {list(p)} is outside its room", key, "pos-outside")
    coords = [int(v) for p in points for v in p] + [0] * 3 * (rt.value("EN_MAKER_PERSON_POINTS") - len(points))
    rec = struct.pack(">BBHH2x" + "h" * len(coords), bits, len(points), clock(h.get("from", "0:00"), at, "from"),
                      clock(h.get("to", "0:00"), at, "to"), *coords)
    rec += ctx.flag_bytes(h.get("when"), at, "when")
    return rec


# ----------------------------------------------------------------------------------------------------------- shops

def write_shop(ctx, shop, where):
    """A shop's items as records of MOD_MAKER_TABLE_SHOPS: (its first record, its count, its five boxes' ids)"""
    rt = ctx.runtime
    need(isinstance(shop, dict), f"{where}: a shop is {{\"items\": [...], ...}}", code="shop-form")
    items = shop.get("items") or []
    top = rt.value("MODSHOP_STOCK_MAX")
    need(isinstance(items, list) and 1 <= len(items) <= top, f"{where}: a shop has 1 to {top} items", "items",
         "shop-items")
    texts = []
    for key, words in SHOP_TEXTS:
        if shop.get(key) is not None:
            texts.append(message(ctx, shop[key], f"{where}'s shop's {key}", key))
        else:
            if key not in ctx.people.shop_texts:
                ctx.people.shop_texts[key] = ctx.text.add(f"people.shop.{key}", {"text": words})
            texts.append(ctx.people.shop_texts[key])
    first = len(ctx.tables[rt.value("MOD_MAKER_TABLE_SHOPS")][1])
    for i, it in enumerate(items):
        with guard("items", i, topic="shop"):
            ctx.record("MOD_MAKER_TABLE_SHOPS", shop_item(ctx, it, f"{where}'s shop, its item {i}"))
    return first, len(items), texts


def shop_item(ctx, it, at):
    """An item of a shop's: its record"""
    rt = ctx.runtime
    need(isinstance(it, dict), f"{at}: an item is {{\"item\": ITEM, \"price\": n, \"text\": MESSAGE}}")
    gi, got = item_id(ctx, it.get("item"), at, "item")
    obj, gid = counter_model(ctx, it["item"])
    price = it.get("price")
    need(isinstance(price, int) and 0 <= price <= rt.value("EN_MAKER_PERSON_RUPEES_MAX"),
         f"{at}: its price is 0 to {rt.value('EN_MAKER_PERSON_RUPEES_MAX')} rupees", "price")
    need(choices_of(ctx, it.get("text")) == 3, f"{at}: its box is a {{three-choice}} message (buy, something "
                                               "else, no thanks)", "text", "shop-text")
    text = message(ctx, it["text"], at, "text")
    rec = struct.pack(">hhHhbxH", gi, price, text, obj, gid, got)
    rec += ctx.flag_bytes(it.get("once"), at, "once")
    return rec
