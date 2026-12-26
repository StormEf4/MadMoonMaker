"""
The Zelda maker's cutscenes (maker/README.md, "Cutscenes"), played: maker/projects/cutscenes.json written into the
runtime, its films as their records say. The route, maker_cutscenes: out of South Clock Town by the project's door (the
core's steps); Link walked into the foyer's event, which spawns its cutscene (En_Maker_Cutscene, its params the film's
record) and the film begins on the side gate: Ada's cast row taken, its clock running from 0, a flash on the screen,
Ada walked by her row to where her walk clip ends; its box that waits (the director's clock held while it's up), and
under it Link's pose held by the pose layer and Ada's act and pose through her row (the film on once A closes it, her
pose gone with its clip), its box that closes by itself (the film running on under it, then the box gone by itself);
the film over, Ada's row given back, Link let go, its once flag set; Link back into the event, which spawns the film
again, seen: it doesn't play. Link into the foyer's other event, whose film is stop
motion: Link and Ada dolls, each picture's places and poses on them as it comes round, Link's limbs as they're drawn
straight down, then out to his sides, as he was posed, whatever his animation; both back to life after. In it too, two
of the editor's ready animations: Link up off the ground spinning, then through the air head over heels, as high, as far
and as many times round as their keys say, his feet over his shoulders on the way, and left where the last key puts
him. Then through the door into the hall, whose film plays as Link comes in by that door: its
fade from black, and Start skipping it a second in (Link put where his walk clip ends, the film over, the screen's fill
off). And each room's memory against the meter.

Every number is the project's, as makerkit writes it (maker_setup, the core's), or the runtime's manifest's (its
records' and its actor's offsets): never one of the route's. Part of tools/playtest/route.py (the runtime's copy only),
after maker.py: its names are route.py's globals, the core's helpers among them.
"""

CUTSCENES_START_FRAMES = 300    # The event's film begun once Link is in its box (its settle and the gate)
CUTSCENES_BOX_FRAMES = 400      # A box up, or printed in full
CUTSCENES_HOLD_FRAMES = 40      # Frames the clock is watched holding while a box that waits is up
CUTSCENES_END_FRAMES = 600      # The film over once its last box is closed
CUTSCENES_NEAR = 12             # Ada (or Link) within this of where a walk ends (xz)
CUTSCENES_SKIP_AFTER = 30       # Frames into the hall's film before Start
CUTSCENES_STRAIGHT = 0.985      # How near a doll's limb is to the way its pose says (the cosine between them)


def cs_off(r, field):
    return maker_value(r, f"offsetof(EnMakerCutscene, {field})")


def cs_value(r, name):
    return maker_value(r, f"EN_MAKER_CUTSCENE_{name}")


def cs_find(r, index):
    """The En_Maker_Cutscene actor of film `index` (its params), or None"""
    g = r.g
    cid = maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_CUTSCENE"]
    for addr, actor_id, cat, params in g.actors():
        if actor_id == cid and params == index:
            return addr
    return None


def cs_index(r, name):
    return maker_setup(r)[3].cutscene_index[name]


def cs_state(r, addr):
    return r.g.m.u8(addr + cs_off(r, "state"))


def cs_frame(r, addr):
    return mm.s16(r.g.m.u16(addr + cs_off(r, "frame")))


def cs_clip(r, name, track_kind, who=None, k=0):
    """The project's clip `k` of the film's first track of a kind (and who)"""
    project = maker_setup(r)[0]
    cs = next(c for c in project["cutscenes"] if c["name"] == name)
    track = next(t for t in cs["tracks"] if t["kind"] == track_kind and (who is None or t.get("who") == who))
    return track["clips"][k]


def cs_cast(r):
    """The cast rows (mod_maker.h's ModMakerCast) as the runtime has them: [(person, (x, y, z), talking)]"""
    g = r.g
    at = g.sym("gModMakerCast")
    size = maker_value(r, "sizeof(ModMakerCast)")
    out = []
    for k in range(maker_value(r, "MOD_MAKER_CAST")):
        row = at + k * size
        pos = row + maker_value(r, "offsetof(ModMakerCast, pos)")
        out.append((mm.s16(g.m.u16(row + maker_value(r, "offsetof(ModMakerCast, person)"))),
                    tuple(mm.f32(g.m.u32(pos + 4 * i)) for i in range(3)),
                    g.m.u8(row + maker_value(r, "offsetof(ModMakerCast, talking)"))))
    return out


def cs_seen(r, name):
    """(its place flag's row name, set) of a once film's flag (makerkit's, past the project's own)"""
    project, manifest, makerkit, ctx = maker_setup(r)
    n = ctx.flags[f"cutscene:{name}"]
    keep = manifest["values"]["MOD_MAKER_FLAGS_KEEP"]
    row = f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}" if n < keep else f"MOD_PLACE_FLAG_MAKER_CYCLE_{n - keep:02}"
    return row, r.g.flag(row)


def cs_describe(r, addr):
    if addr is None:
        return "no film actor"
    return f"state {cs_state(r, addr)}, frame {cs_frame(r, addr)}, {r.describe()}"


CUTSCENES_EVENT = "maker: an event's cutscene begins on the side gate, a person in its cast"
CUTSCENES_WAIT = "maker: a box that waits holds the film's clock at its clip's end"
CUTSCENES_RIG = ("maker: under it, Link's pose held (the pose layer), Ada's act and pose (her cast row); A lets the "
                 "film go on, and her pose goes with its clip")
CUTSCENES_SAY = "maker: a box that closes by itself, the film running on under it, and the film over"
CUTSCENES_ONCE = "maker: a once cutscene played again by its event: seen, it doesn't play"
CUTSCENES_PUPPETS = ("maker: a stop motion film: Link and a person dolls, each picture's places and poses on them, "
                     "Link's limbs drawn as he was posed")
CUTSCENES_MOVES = ("maker: ready animations that leave the ground: Link up and round, then over and ahead, as their keys "
                   "say, and left where they end")
CUTSCENES_DOOR = "maker: a cutscene that plays as Link comes in by a door, skipped with Start"


def step_cutscenes_event(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    index = cs_index(r, "hello")
    event = next(p for p in project["scenes"][0]["rooms"][0]["put"] if p["kind"] == "event")
    x0, z0, x1, z1 = event["when"]["inside"]
    row, seen = cs_seen(r, "hello")
    if seen:
        raise Fail("place", f"the film's once flag ({row}) is set before it ever played")
    if cs_find(r, index) is not None:
        raise Fail("place", "the event's film is there before the event happened")
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 20, 900, "Link into the event's box",
                         until=lambda: cs_find(r, index) is not None)
    addr = None

    def begun():
        nonlocal addr
        addr = cs_find(r, index)
        return addr is not None and cs_state(r, addr) == cs_value(r, "STATE_PLAY")
    yield from r.wait(begun, CUTSCENES_START_FRAMES, "the event's film begun", kind="place",
                      seen=lambda: cs_describe(r, cs_find(r, index)))
    r.cs_addr = addr
    rec = bytes(g.m.u8(addr + cs_off(r, "rec") + i) for i in range(maker_value(r, "sizeof(ModMakerCutsceneRec)")))
    rows = ctx.tables[manifest["values"]["MOD_MAKER_TABLE_CUTSCENES"]][1]
    if rec != rows[index]:
        raise Fail("place", f"the film's record in play is {rec.hex()}, the pool's {rows[index].hex()}")
    ada = people_put(r, "ada")[1]
    cast = [c for c in cs_cast(r) if c[0] >= 0]
    r.note("maker: the film's cast", [c[0] for c in cast])
    if ada not in [c[0] for c in cast]:
        raise Fail("place", f"Ada (record {ada}) isn't in the film's cast rows ({cast})")
    if not g.link_held():
        raise Fail("place", "the film is on and Link isn't held")
    flash = cs_off(r, "flash")
    r.note("maker: the film's flash on", g.m.u8(addr + flash + 3))
    # Ada's walk: her row (and her actor) where her walk clip ends, once its time is up
    walk = cs_clip(r, "hello", "actor", "ada")
    end = int(round((walk["at"] + walk["seconds"]) * 20))
    tx, _, tz = walk["to"]
    yield from r.wait(lambda: cs_frame(r, addr) > end, end + 60, "the film past Ada's walk", kind="place",
                      seen=lambda: cs_describe(r, addr))
    person = people_find(r, people_put(r, "ada")[0])
    px, _, pz = g.pos(person)
    r.note("maker: Ada after her walk", f"({px:.0f}, {pz:.0f}), her clip's end ({tx}, {tz})")
    if math.hypot(px - tx, pz - tz) > CUTSCENES_NEAR:
        raise Fail("place", f"Ada is at ({px:.0f}, {pz:.0f}), not where her walk ends ({tx}, {tz})")


def step_cutscenes_wait(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    addr = r.cs_addr
    want = ctx.text.id("ada_line1")
    clip = cs_clip(r, "hello", "words", k=0)
    end = int(round(clip["at"] * 20)) + int(round(clip["seconds"] * 20))
    yield from r.wait(lambda: g.text_box() and g.text_id() == want, CUTSCENES_BOX_FRAMES,
                      f"Ada's first box (0x{want:04X})", kind="place", seen=lambda: cs_describe(r, addr))
    at = cs_frame(r, addr)
    talking = [c for c in cs_cast(r) if c[0] >= 0 and c[2]]
    r.note("maker: the clock as the box came up", at)
    r.note("maker: speaking", [c[0] for c in talking])
    if not talking:
        raise Fail("place", "Ada's box is up and no cast row says she speaks")
    # The film runs on under it till its clip's end, and holds there while the box is up
    yield from r.wait(lambda: cs_frame(r, addr) >= end, end - at + 60, f"the film at the box's clip end ({end})",
                      kind="place", seen=lambda: cs_describe(r, addr))
    held = cs_frame(r, addr)
    r.note("maker: the clock held at", held)
    if held != end:
        raise Fail("place", f"the film's clock passed its waiting box's end ({end}) to {held}")
    yield from r.idle(CUTSCENES_HOLD_FRAMES)
    if cs_frame(r, addr) != held:
        raise Fail("place", f"the film's clock went on from {held} to {cs_frame(r, addr)} while its box waited")
    r.cs_held = held


def cs_bend(r, at, joint):
    """A pose's bend of joint `joint` (MODPOSE_*'s place) at `at` (a ModPose): (x, y, z) binary angles"""
    return tuple(mm.s16(r.g.m.u16(at + joint * 6 + 2 * i)) for i in range(3))


def cs_angle(deg):
    n = int(round(deg * 0x10000 / 360.0)) & 0xFFFF
    return n - 0x10000 if n >= 0x8000 else n


def step_cutscenes_rig(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    addr = r.cs_addr
    held = r.cs_held
    poses = addr + cs_off(r, "poses")
    size = maker_value(r, "sizeof(ModPose)")
    joints = makerkit.parts.cutscenes.JOINTS
    # Link's pose (held past its clip's end): the pose layer asked for it this frame, the clip's last key's bends
    link_pose, link_frame = g.m.u32(g.sym("gModPose")), g.m.u32(g.sym("gModPose") + 4)
    r.note("maker: Link's pose asked", f"0x{link_pose:08X} (the film's 0x{poses:08X}), frame {link_frame}")
    if link_pose != poses:
        raise Fail("place", f"the pose layer has Link's pose at 0x{link_pose:08X}, not the film's (0x{poses:08X})")
    link_track = next(t for t in next(c for c in project["cutscenes"] if c["name"] == "hello")["tracks"]
                      if t["kind"] == "actor" and t.get("name") == "Link's pose")
    last = link_track["clips"][0]["keys"][-1]["bends"]
    for name, (a, b, c) in last.items():
        j = joints.index(name)
        want = (cs_angle(-a if name in makerkit.parts.cutscenes.JOINTS_BACKWARD else a), cs_angle(b), cs_angle(c))
        got = cs_bend(r, poses, j)
        if got != want:
            raise Fail("place", f"Link's pose's {name} is {got}, its last key's {want}")
    r.note("maker: Link's right shoulder", cs_bend(r, poses, joints.index("right_shoulder")))
    # Ada: her act (an animation of her look's), and her pose through her cast row, at its last key
    person = people_find(r, people_put(r, "ada")[0])
    shows = g.m.u8(person + maker_value(r, "offsetof(EnMakerPerson, castShows)"))
    r.note("maker: what Ada plays", shows)
    if shows != maker_value(r, "EN_MAKER_PERSON_CAST_ACT"):
        raise Fail("place", f"Ada plays {shows}, not her act (EN_MAKER_PERSON_CAST_ACT)")
    ada = people_put(r, "ada")[1]
    at = g.sym("gModMakerCast")
    row_size = maker_value(r, "sizeof(ModMakerCast)")
    k = next(k for k, c in enumerate(cs_cast(r)) if c[0] == ada)
    pose = g.m.u32(at + k * row_size + maker_value(r, "offsetof(ModMakerCast, pose)"))
    r.note("maker: Ada's pose", f"0x{pose:08X}, head {cs_bend(r, pose, joints.index('head')) if pose else None}")
    if pose != poses + size * (1 + k):
        raise Fail("place", f"Ada's cast row's pose is 0x{pose:08X}, not the film's for her row (0x"
                            f"{poses + size * (1 + k):08X})")
    if cs_bend(r, pose, joints.index("head")) != (cs_angle(-20), cs_angle(15), 0):
        raise Fail("place", f"Ada's head is bent {cs_bend(r, pose, joints.index('head'))}, not her key's")
    yield from r.wait(lambda: g.msg_mode() == L["MSGMODE_TEXT_DONE"], CUTSCENES_BOX_FRAMES, "Ada's box printed",
                      seen=r.describe)
    yield from r.press("A")
    yield from r.wait(lambda: cs_frame(r, addr) > held + 5, 120, "the film's clock on again after A", kind="place",
                      seen=lambda: cs_describe(r, addr))
    r.note("maker: the clock after A", cs_frame(r, addr))
    yield from r.wait(lambda: g.m.u32(at + k * row_size + maker_value(r, "offsetof(ModMakerCast, pose)")) == 0, 120,
                      "Ada's pose let go at its clip's end", kind="place", seen=lambda: cs_describe(r, addr))


def step_cutscenes_say(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    addr = r.cs_addr
    clip = cs_clip(r, "hello", "words", k=1)
    want = ctx.text.id(f"cutscene hello: ada_line2 ({int(round(clip['seconds'] * 20))})")
    yield from r.wait(lambda: g.text_box() and g.text_id() == want, CUTSCENES_BOX_FRAMES,
                      f"Ada's box that closes itself (0x{want:04X})", kind="place", seen=lambda: cs_describe(r, addr))
    at = cs_frame(r, addr)
    yield from r.idle(10)
    if cs_frame(r, addr) <= at:
        raise Fail("place", f"the film's clock held at {at} under a box that closes itself")
    yield from r.wait(lambda: not g.text_box(), CUTSCENES_BOX_FRAMES, "the box gone by itself", kind="place",
                      seen=r.describe)
    yield from r.wait(lambda: cs_state(r, addr) == cs_value(r, "STATE_DONE"), CUTSCENES_END_FRAMES, "the film over",
                      kind="place", seen=lambda: cs_describe(r, addr))
    cast = [c for c in cs_cast(r) if c[0] >= 0]
    row, seen = cs_seen(r, "hello")
    r.note("maker: the film's once flag", f"{row}: {seen}")
    r.note("maker: the film played", g.m.u32(addr + cs_off(r, "times")))
    if cast:
        raise Fail("place", f"the film is over and its cast rows are still taken ({cast})")
    if not seen:
        raise Fail("place", f"the film is over and its once flag ({row}) isn't set")
    yield from r.settle(300, "Link free after the film")


def step_cutscenes_once(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    index = cs_index(r, "hello")
    event = next(p for p in project["scenes"][0]["rooms"][0]["put"] if p["kind"] == "event")
    x0, z0, x1, z1 = event["when"]["inside"]
    old = r.cs_addr
    # Out of the event's box (its condition stops holding), and back in: it happens again ("every"), its film seen
    yield from r.walk_to((x0 + x1) / 2, z1 + 120, 20, 600, "Link out of the event's box")
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 20, 600, "Link back into the event's box")
    fresh = []

    def spawned():
        cid = maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_CUTSCENE"]
        fresh[:] = [a for a, i, c, p in g.actors() if i == cid and p == index and a != old]
        return bool(fresh) or any(a for a, i, c, p in g.actors() if i == cid and p == index and
                                  g.m.u32(a + cs_off(r, "times")) == 0 and cs_state(r, a) ==
                                  cs_value(r, "STATE_DONE"))
    yield from r.wait(spawned, 300, "the event's film spawned again", kind="place", seen=r.describe)
    yield from r.idle(30)
    for addr in [a for a, i, c, p in g.actors() if p == index and
                 i == maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_CUTSCENE"]]:
        if addr == old:
            continue
        r.note("maker: the film again", cs_describe(r, addr))
        if cs_state(r, addr) != cs_value(r, "STATE_DONE") or g.m.u32(addr + cs_off(r, "times")) != 0:
            raise Fail("place", f"the once film played again ({cs_describe(r, addr)})")
    if g.link_held():
        raise Fail("place", "Link is held: the seen film began")


def cs_limb(r, a, b):
    """The way from one of Link's body parts to another as he was last drawn (Player's bodyPartsPos), a unit long"""
    g = r.g
    at = g.player() + maker_value(r, "offsetof(Player, bodyPartsPos)")
    ends = [tuple(mm.f32(g.m.u32(at + maker_value(r, f"PLAYER_BODYPART_{p}") * 12 + 4 * i)) for i in range(3))
            for p in (a, b)]
    way = [q - p for p, q in zip(*ends)]
    size = math.sqrt(sum(n * n for n in way)) or 1.0
    return tuple(n / size for n in way)


def step_cutscenes_puppets(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    index = cs_index(r, "puppets")
    clip = cs_clip(r, "puppets", "puppet")
    event = next(p for p in project["scenes"][0]["rooms"][0]["put"] if p.get("cutscene") == "puppets")
    x0, z0, x1, z1 = event["when"]["inside"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 20, 900, "Link into the stop motion's event",
                         until=lambda: cs_find(r, index) is not None)
    addr = None

    def begun():
        nonlocal addr
        addr = cs_find(r, index)
        return addr is not None and cs_state(r, addr) == cs_value(r, "STATE_PLAY")
    yield from r.wait(begun, CUTSCENES_START_FRAMES, "the stop motion film begun", kind="place",
                      seen=lambda: cs_describe(r, cs_find(r, index)))
    ada = people_put(r, "ada")[1]
    person = people_find(r, people_put(r, "ada")[0])
    poses = addr + cs_off(r, "poses")
    size = maker_value(r, "sizeof(ModPose)")
    joints = makerkit.parts.cutscenes.JOINTS
    slot = 1 + next(k for k, c in enumerate(cs_cast(r)) if c[0] == ada)
    shows = person + maker_value(r, "offsetof(EnMakerPerson, castShows)")
    # Each picture, a frame or two after it comes round (the people take their rows on their own update, and Link's
    # limbs are where he was last drawn)
    at = int(round(clip["at"] * 20))
    for n, picture in enumerate(clip["pictures"]):
        yield from r.wait(lambda: cs_frame(r, addr) >= at + 2, 200, f"picture {n + 1}", kind="place",
                          seen=lambda: cs_describe(r, addr))
        frame = cs_frame(r, addr)
        at += clip["each"] * picture.get("hold", 1)
        if frame >= at:
            raise Fail("place", f"picture {n + 1} was gone before it was read (frame {frame}, its last {at - 1})")
        for who, doll in picture["dolls"].items():
            x, y, z = g.link_pos() if who == "link" else g.pos(person)
            want = doll["pos"]
            if math.dist((x, y, z), want) > 1.5:
                raise Fail("place", f"picture {n + 1}: {who} is at ({x:.1f}, {y:.1f}, {z:.1f}), its doll at {want}")
            pose = poses + (0 if who == "link" else slot) * size
            lift = mm.s16(g.m.u16(pose + maker_value(r, "offsetof(ModPose, lift)")))
            straight = g.m.u8(pose + maker_value(r, "offsetof(ModPose, straight)"))
            if lift != doll.get("lift", 0) or straight != maker_value(r, "MODPOSE_STRAIGHT"):
                raise Fail("place", f"picture {n + 1}: {who}'s pose has lift {lift}, straight {straight}")
            for j, name in enumerate(joints):
                a, b, c = doll["bends"].get(name, (0, 0, 0))
                bend = (cs_angle(-a if name in makerkit.parts.cutscenes.JOINTS_BACKWARD else a), cs_angle(b),
                        cs_angle(c))
                if cs_bend(r, pose, j) != bend:
                    raise Fail("place", f"picture {n + 1}: {who}'s {name} is {cs_bend(r, pose, j)}, not {bend}")
        if g.m.u8(shows) != maker_value(r, "EN_MAKER_PERSON_CAST_DOLL"):
            raise Fail("place", f"picture {n + 1}: Ada shows {g.m.u8(shows)}, not a doll")
        # Link as he's drawn: every limb he has no bend on straight down; his arms out level (90 degrees)
        bends = picture["dolls"]["link"]["bends"]
        arms = [bends.get(f"{s}_shoulder", [0, 0, 0]) for s in ("left", "right")]
        if not bends or all(a == [0, 90, 0] for a in arms):
            yaw = math.radians(picture["dolls"]["link"]["yaw"])
            for a, b in (("SHOULDER", "FOREARM"), ("FOREARM", "HAND"), ("THIGH", "SHIN"), ("SHIN", "FOOT")):
                for side in ("LEFT", "RIGHT") if a in ("SHOULDER", "FOREARM") else ("LEFT",):
                    way = cs_limb(r, f"{side}_{a}", f"{side}_{b}")
                    out = 1 if side == "LEFT" else -1
                    want = (out * math.cos(yaw), 0, -out * math.sin(yaw)) if bends and a in ("SHOULDER", "FOREARM") \
                        else (0, -1, 0)
                    near = sum(p * q for p, q in zip(way, want))
                    r.note(f"maker: picture {n + 1}, Link's {side.lower()} {a.lower()}", f"{near:.4f}")
                    if near < CUTSCENES_STRAIGHT:
                        raise Fail("place", f"picture {n + 1}: Link's {side.lower()} {a.lower()} goes "
                                            f"({way[0]:.2f}, {way[1]:.2f}, {way[2]:.2f}), its pose {want}")
    r.cs_addr = addr
    yield from r.wait(lambda: g.m.u8(shows) == maker_value(r, "EN_MAKER_PERSON_CAST_OWN"), 30,
                      "Ada back to life after it", kind="place", seen=r.describe)


def cs_turn(was, now):
    """How far an s16 angle went round from one frame to the next, in degrees (less than half round)"""
    return ((now - was + 0x8000) % 0x10000 - 0x8000) * 360.0 / 0x10000


def step_cutscenes_moves(r):
    g = r.g
    addr = r.cs_addr
    lift_at = addr + cs_off(r, "poses") + maker_value(r, "offsetof(ModPose, lift)")
    body = g.player() + maker_value(r, "offsetof(Player, bodyPartsPos)") + 4  # (a part's height)
    parts = [maker_value(r, f"PLAYER_BODYPART_LEFT_{p}") * 12 for p in ("SHOULDER", "FOOT")]
    x, y, z = g.link_pos()
    yaw = g.yaw(g.player())
    for k in range(2):
        clip = cs_clip(r, "puppets", "actor", "link", k)
        name, keys = clip["name"], clip["keys"]
        start, frames = int(round(clip["at"] * 20)), int(round(clip["seconds"] * 20))
        moves = [key.get("move", (0, 0, 0)) for key in keys]
        spin, flip = keys[-1].get("spin", 0), keys[-1].get("flip", 0)
        yield from r.wait(lambda: cs_frame(r, addr) >= start, 200, f"{name} begun", kind="place",
                          seen=lambda: cs_describe(r, addr))
        high, risen, over, round_, last, angle = 0, 0.0, 0.0, 0.0, cs_frame(r, addr), None
        while cs_frame(r, addr) < start + frames:
            now = g.yaw(g.player())
            if angle is not None:
                round_ += cs_turn(angle, now)
            angle = now
            high = max(high, mm.s16(g.m.u16(lift_at)))
            shoulder, foot = (mm.f32(g.m.u32(body + p)) for p in parts)
            risen, over = max(risen, foot - y), max(over, foot - shoulder)
            yield from r.wait(lambda: cs_frame(r, addr) != last, 60, f"{name}'s next frame", kind="place",
                              seen=lambda: cs_describe(r, addr))
            last = cs_frame(r, addr)
        yield from r.idle(2)
        # Where its last key puts him: its left and ahead of how he stood
        left, _, ahead = moves[-1]
        c, s = math.cos(yaw * math.pi / 0x8000), math.sin(yaw * math.pi / 0x8000)
        want = (x + c * left + s * ahead, z - s * left + c * ahead)
        px, _, pz = g.link_pos()
        top = max(m[1] for m in moves)
        r.note(f"maker: {name}", f"up {high} (its feet {risen:.0f}) of {top}, round {round_:.0f} of {spin}, feet over "
                                 f"shoulders {over:.0f}, at ({px:.0f}, {pz:.0f}) for ({want[0]:.0f}, {want[1]:.0f})")
        if high < top * 0.9 or risen < top * 0.75:
            raise Fail("place", f"{name}: Link went up {high} (his feet {risen:.0f}), its keys {top}")
        if abs(round_ - spin) > 25:
            raise Fail("place", f"{name}: Link went round {round_:.0f} degrees, its keys {spin}")
        if (over > 15) != bool(flip):
            raise Fail("place", f"{name}: Link's feet were {over:.0f} over his shoulders, its keys turn him over {flip}")
        if math.hypot(px - want[0], pz - want[1]) > 2:
            raise Fail("place", f"{name}: Link is at ({px:.0f}, {pz:.0f}), its last key at ({want[0]:.0f}, "
                                f"{want[1]:.0f})")
        x, z = px, pz
    yield from r.wait(lambda: cs_state(r, addr) == cs_value(r, "STATE_DONE"), CUTSCENES_END_FRAMES,
                      "the film over", kind="place", seen=lambda: cs_describe(r, addr))
    yield from r.settle(300, "Link free after the film")


def step_cutscenes_door(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    desc = project["scenes"][0]
    scene = ctx.scenes[desc["name"]]
    index = cs_index(r, "into_hall")
    kind, rooms, (dx, dy, dz), actor = maker_doors(scene)[0]
    door = None
    for addr, actor_id, cat, params in g.actors(L["ACTORCAT_DOOR"]):
        x, _, z = g.pos(addr)
        if math.hypot(x - dx, z - dz) < 40:
            door = addr
    if door is None:
        raise Fail("place", f"the door between the foyer and the hall isn't at ({dx}, {dz})")
    hall = scene.room("hall", "the play test").index
    yield from maker_open_door(r, door, maker_scene_id(r, desc["name"]), "the hall's door", room=hall)
    addr = None

    def begun():
        nonlocal addr
        addr = cs_find(r, index)
        return addr is not None and cs_state(r, addr) == cs_value(r, "STATE_PLAY")
    yield from r.wait(begun, CUTSCENES_START_FRAMES, "the hall's film begun as Link came in by its door",
                      kind="place", seen=lambda: cs_describe(r, cs_find(r, index)))
    yield from r.wait(lambda: cs_frame(r, addr) >= CUTSCENES_SKIP_AFTER, 120, "a second into the hall's film",
                      seen=lambda: cs_describe(r, addr))
    flash = cs_off(r, "flash")
    r.note("maker: the hall's fade on", g.m.u8(addr + flash + 3))
    yield from r.press("START")
    yield from r.wait(lambda: cs_state(r, addr) == cs_value(r, "STATE_DONE"), 60, "the hall's film skipped",
                      kind="place", seen=lambda: cs_describe(r, addr))
    skipped = g.m.u8(addr + cs_off(r, "skipped"))
    walk = cs_clip(r, "into_hall", "actor", "link")
    tx, _, tz = walk["to"]
    lx, _, lz = g.link_pos()
    r.note("maker: skipped", skipped)
    r.note("maker: Link after the skip", f"({lx:.0f}, {lz:.0f}), his walk's end ({tx}, {tz})")
    if not skipped:
        raise Fail("place", "the hall's film ended, not by Start")
    if math.hypot(lx - tx, lz - tz) > CUTSCENES_NEAR:
        raise Fail("place", f"Link is at ({lx:.0f}, {lz:.0f}) after the skip, not where his walk ends ({tx}, {tz})")
    if g.m.u8(addr + flash + 3):
        raise Fail("place", "the screen's fill is still on after the film")
    yield from r.settle(300, "Link free after the skipped film")


ROUTES["maker_cutscenes"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step(CUTSCENES_EVENT, step_cutscenes_event, critical=True),
    Step(CUTSCENES_WAIT, step_cutscenes_wait),
    Step(CUTSCENES_RIG, step_cutscenes_rig),
    Step(CUTSCENES_SAY, step_cutscenes_say),
    Step(CUTSCENES_ONCE, step_cutscenes_once),
    Step(CUTSCENES_PUPPETS, step_cutscenes_puppets),
    Step(CUTSCENES_MOVES, step_cutscenes_moves),
    Step(CUTSCENES_DOOR, step_cutscenes_door),
    Step(MAKER_MEMORY, step_maker_memory),
]
