"""
The cutscenes part (the runtime's En_Maker_Cutscene, maker/runtime/parts/cutscenes.py): a project's films, made on the
editor's timeline, each a record of MOD_MAKER_TABLE_CUTSCENES and its clips records of MOD_MAKER_TABLE_CLIPS (the
actor's params its record's index).

  "cutscenes": [{"name": "the_reveal",
                 "scene": "keep", "room": "hall",       where it happens: its spots are that scene's (the game's units)
                 "plays": "event" | "enter" | {"door": n},   what plays it: an event that names it ("cutscene"), Link
                                                         coming into its room, or coming in through door n of its scene
                                                         (one of its room's doors)
                 "once": true,                           only the first time ever (else each time it's played)
                 "skip": true,                           Start skips it
                 "seconds": n,                           its length (none: the end of its last clip)
                 "tracks": [TRACK, ...]}]

A track: {"kind": KIND, "name": "...", "who": WHO, "muted": false, "clips": [CLIP, ...]}: its clips, each from "at"
seconds into the film for "seconds" (each kind's default below). A muted track is left out (the editor's). Kinds:
  camera   {"shot": "still", "eye": POS, "look": POS}                  where the camera is and what it looks at
           {"shot": "move", "eye": POS, "look": POS, "to_eye": POS, "to_look": POS, "ease": EASE}   a move over the clip
           {"shot": "orbit", "look": POS, "distance": 300, "height": 120, "from": deg, "turn": deg}  round a spot
           {"shot": "follow", "who": WHO, "distance": 200, "height": 80, "side": 0, "look_up": 40}  behind someone
           {"shot": "face", "who": WHO, "distance": 90, "height": 0}    a close look at someone's face
           {"shot": "two", "who": WHO, "with": WHO, "height": 60}       two people in one frame, side on
           any shot: "glide": true (eased into from the last shot; else a cut), "zoom": degrees (the view's width,
           10 to 120; none the usual 60). A shot holds until the next one; before the first, the camera stays where
           the game had it
  words    {"text": MESSAGE, "who": WHO or null, "wait": true}          a box of words (a message of the project's
           "text"), said by someone (placed by them) or no one: "wait" holds the film at the clip's end until the player
           closes it (the film runs on under it till then); else it closes by itself at the clip's end (makerkit
           writes a copy with a fade)
  actor    the track's "who" (Link, or a person), each clip what they do:
           {"do": "walk", "to": POS, "run": false}                      walks (or runs) there over the clip
           {"do": "turn", "yaw": deg}                                   turns to face a way
           {"do": "face", "toward": WHO or POS}                         turns to face someone or a spot
           {"do": "place", "to": POS, "yaw": deg}                       put there at once (best behind a fade)
           {"do": "act", "act": ANIM, "loop": L, "speed": 1, "first_frame": 0, "last_frame": n, "blend": 5}
                                                                        plays an animation of the game's (the library's:
                                                                        Link's, or the person's look's, by its name),
                                                                        "loop" its library's by default, "speed" 0 to 4
                                                                        (0 holds "first_frame": a pose of it), "blend"
                                                                        frames from what it did; "seconds" by default
                                                                        its length. It stays until the next act or walk
           {"do": "pose", "keys": [KEY, ...], "hold": false}           the rig: a pose laid over whatever they play,
                                                                        its keys eased one into the next, off at the
                                                                        clip's end (or kept to the film's: "hold");
                                                                        "exact": the whole stance, its arms and legs
                                                                        from hanging straight and not from what they
                                                                        play, eased into over its first key and out
                                                                        over its last;
                                                                        "name" the editor's label for it
  puppet   {"each": 3, "pictures": [PICTURE, ...]}                      stop motion: a film of pictures, each held "each"
                                                                        frames (20 a second: 3 is about 7 pictures a
                                                                        second), Link and the people its dolls. It
                                                                        lasts its pictures ("seconds" isn't read)
  screen   {"do": "fade_out" | "fade_in" | "flash", "color": [r, g, b]} a fade to a colour (kept until a fade_in), from
                                                                        it, or a flash of it
           {"do": "shake" | "quake", "strength": n}                     the camera shaken, the ground quaking
  sound    {"do": "music", "song": NA_BGM_X}                            a song, faded in over the clip (left playing)
           {"do": "silence"}                                            the music faded out over the clip
           {"do": "sound", "sound": NA_SE_X}                            a sound of the game's (SOUNDS)
KEY: {"at": seconds into the clip, "ease": EASE or "step", "bends": {JOINT: [a, b, c], ...}, "move": [left, up,
forward], "spin": deg, "flip": deg}: the pose there, eased into from the key before ("step": held, then at once), and
how far it has them from where they stood and faced as the clip began: moved (the game's units, to their left, up off
the ground, forward), spun round to their left and turned head over heels forward, any number of times (720: twice).
They stay where the last key puts them (but come down). JOINT one of JOINTS, its three numbers degrees (-180 to 180, each
going the shorter way from one key to the next):
  hips, chest      [lean forward, lean to its right, turn to its left]       head  [nod down, tilt to its right, turn
  shoulders, hips of the legs [raise forward, raise outward, twist outward]        to its left]
  elbows, wrists   [bend up and forward, outward, twist outward]             knees [bend back, outward, twist outward]
  ankles           [toes up, outward, twist outward]
each about the character's own axes, so a pose means the same on Link and every look (the pose layer, mod_pose.h).
Looks lack a few joints (the woman's wrists, the old woman's and the scholar's legs, the deku's chest): there, nothing. A
person who is one of the game's models ("model") has none of them: moved, turned and lifted, never bent.
PICTURE: {"hold": 1, "dolls": {WHO: {"pos": POS, "yaw": deg, "lift": 0, "bends": {JOINT: [a, b, c], ...}}, ...}}: where
each doll's feet are, the way it faces, its body lifted off them (below 0: down, sat or crouched) and its pose, all at
once, shown "hold" times as long. A doll stands straight, its arms and legs hanging (the runtime's MODPOSE_STRAIGHT), before
its bends, whatever it does in the game, so it looks as it was posed; one a picture leaves out stays as it was. From its
first picture to the film's last it's a doll, held still; after, it comes back to life where it stands.
WHO: "link", or a person's "name" (a person put in a room of the cutscene's scene). POS: [x, y, z] in the game's units.
EASE: "smooth" (the default), "linear", "out" (fast, then gentle), "in" (gentle, then fast).

An event plays one with "cutscene": its name (puzzles.py). Its saved state: a once cutscene has a kept flag of its own
(makerkit takes one of the project's kept flags for it, past the project's own), set as it begins.
"""

import math
import struct

from ..base import MakerError, at, guard, need, warn

FRAMES_A_SECOND = 20
SHOTS = ("still", "move", "orbit", "follow", "face", "two")
EASES = ("smooth", "linear", "out", "in")
DOES = ("walk", "turn", "face", "place", "act", "pose")
# The rig's joints (mod_pose.h's MODPOSE_* order), and those whose first number is the other way round about the
# character's right-hand axis (the pose layer's x: a hanging part forward), so each reads as a beginner says it
JOINTS = ("hips", "chest", "head", "left_shoulder", "left_elbow", "left_wrist", "right_shoulder", "right_elbow",
          "right_wrist", "left_hip", "left_knee", "left_ankle", "right_hip", "right_knee", "right_ankle")
JOINTS_BACKWARD = ("hips", "chest", "head", "left_knee", "right_knee")
KEY_EASES = EASES + ("step",)
EACH_MAX = 20     # A stop motion picture's frames at most: a second
PICTURE_HOLDS = 40  # ...shown this many times as long at most
LIFT_MAX = 2000
MOVE_MAX = 4000   # How far a pose's key moves someone at most, each way
SPIN_MAX = 7200   # ...and how far round it turns them: twenty times
SPEED_MAX = 4
BLEND_MAX = 30
SCREENS = ("fade_out", "fade_in", "flash", "shake", "quake")
SOUND_DOES = ("music", "silence", "sound")
KINDS = ("camera", "words", "actor", "puppet", "screen", "sound")
PLAYS = ("event", "enter")
# The game's sounds a clip may play (the runtime's manifest has their numbers: maker/runtime/parts/cutscenes.py)
SOUNDS = ("NA_SE_SY_CORRECT_CHIME", "NA_SE_SY_ERROR", "NA_SE_SY_GET_RUPY", "NA_SE_SY_GET_ITEM",
          "NA_SE_SY_TRE_BOX_APPEAR", "NA_SE_SY_HP_RECOVER", "NA_SE_SY_MESSAGE_PASS", "NA_SE_SY_DEMO_CUT",
          "NA_SE_SY_ATTENTION_ON", "NA_SE_EV_DOOR_OPEN", "NA_SE_EV_STONEDOOR_STOP", "NA_SE_EV_EXPLOSION",
          "NA_SE_EV_BOMB_BOUND", "NA_SE_EV_FLAME_IGNITION", "NA_SE_EV_BLOCK_BOUND", "NA_SE_EV_CHICKEN_CRY_M",
          "NA_SE_EV_DOG_CRY_EVENING", "NA_SE_EV_BIGBELL", "NA_SE_EV_WIND_TRAP", "NA_SE_EV_EARTHQUAKE",
          "NA_SE_EN_DODO_J_CRY", "NA_SE_EN_DEKU_ATTACK", "NA_SE_IT_SWORD_SWING", "NA_SE_IT_SHIELD_BOUND",
          "NA_SE_VO_LI_SURPRISE")
# Each kind's clip's length by default, in seconds (by its shot or what it does)
SECONDS = {"camera": 3.0, "words": 3.0, "walk": 2.0, "turn": 0.5, "face": 0.5, "place": 0.0, "act": 1.0, "pose": 2.0,
           "fade_out": 1.0, "fade_in": 1.0, "flash": 0.5, "shake": 1.0, "quake": 1.0, "music": 1.0, "silence": 1.0,
           "sound": 0.0}
ZOOM_MIN, ZOOM_MAX = 10, 120
DOOR_RADIUS = 180  # How near the door Link is as the room comes in, for a door's cutscene: he's in its doorway
STRENGTH_MAX = 200
# A person's name in a room of a scene (the people part's kind, read as it's put): its record's index
PERSON_KIND = "person"


def prepare(ctx):
    rt = ctx.runtime
    ctx.cutscene_index = {}
    ctx.cutscene_people = {}  # (scene name, a person's name) -> its record's index
    ctx.cutscene_looks = {}   # a person's record's index -> its look (its animations the look's)
    ctx.cutscene_flags = {}
    cutscenes = ctx.project.get("cutscenes")
    if cutscenes is None:
        return
    if not rt.has("ACTOR_EN_MAKER_CUTSCENE"):
        with at("cutscenes"):
            need(not cutscenes, "this runtime has no cutscenes (build it again)", code="runtime-old")
        return
    ctx.declare("MOD_MAKER_TABLE_CUTSCENES", "ModMakerCutsceneRec")
    ctx.declare("MOD_MAKER_TABLE_CLIPS", "ModMakerClipRec")
    if rt.has("MOD_MAKER_TABLE_POSE_KEYS"):
        ctx.declare("MOD_MAKER_TABLE_POSE_KEYS", "ModMakerPoseKeyRec")
    ctx.kinds["cutscene"] = put_cutscene
    # Each person's name noted as it's put, for the cutscenes' WHO (the people part's kind, wrapped)
    person = ctx.kinds.get(PERSON_KIND)
    if person is not None:
        def put_person(ctx, item, where):
            got = person(ctx, item, where)
            if isinstance(item.get("name"), str) and ctx.scene is not None:
                ctx.cutscene_people.setdefault((ctx.scene.name, item.get("name")), got[1])
            ctx.cutscene_looks[got[1]] = "model" if item.get("model") is not None else item.get("look", "man")
            return got
        ctx.kinds[PERSON_KIND] = put_person
    with guard("cutscenes", topic="cutscene"):
        need(isinstance(cutscenes, list), "the project's cutscenes are a list", code="cutscenes-form")
    if not isinstance(cutscenes, list):
        return
    scenes = list(ctx.project.get("scenes") or [])
    copied = set()
    keep = rt.value("MOD_MAKER_FLAGS_KEEP")
    for i, cs in enumerate(cutscenes):
        with guard("cutscenes", i, topic="cutscene"):
            need(isinstance(cs, dict), "a cutscene is {\"name\": ..., \"scene\": ..., \"tracks\": [...]}",
                 code="cutscene-form")
            name = cs.get("name", f"cutscene{i}")
            need(isinstance(name, str) and name, "a cutscene's name is a word", "name")
            need(name not in ctx.cutscene_index, f"two cutscenes are called {name!r}", "name", "cutscene-twice")
            ctx.cutscene_index[name] = i
            if cs.get("once", True):
                nk, nc = ctx.flag_counts
                need(nk < keep, f"cutscene {name!r} is once only, and the project's {keep} kept flags are all taken "
                                "(it needs one of them)", "once", "too-many-flags")
                ctx.flags[f"cutscene:{name}"] = nk
                ctx.flag_counts = (nk + 1, nc)
                ctx.cutscene_flags[name] = nk
            plays = cs.get("plays", "event")
            if plays == "event":
                continue
            # A cutscene its room starts: put in the room's list (a copy of the project's scene, never its own)
            need(plays in PLAYS or (isinstance(plays, dict) and set(plays) == {"door"}),
                 "what plays it is \"event\", \"enter\" or {\"door\": n}", "plays")
            si = scene_number(ctx, cs.get("scene"))
            scene = scenes[si]
            rooms = list(scene.get("rooms") or []) if isinstance(scene, dict) else []
            ri = room_number(rooms, cs.get("room"), cs.get("scene"))
            if si not in copied:
                scene = dict(scene, rooms=rooms)
                scenes[si] = scene
                copied.add(si)
            room = dict(rooms[ri])
            room["put"] = list(room.get("put") or []) + [{"kind": "cutscene", "cutscene": i, "pos": spot_of(room)}]
            rooms[ri] = room
    if copied:
        ctx.project = dict(ctx.project, scenes=scenes)


def scene_number(ctx, name):
    need(isinstance(name, str) and name in ctx.scene_numbers,
         f"there's no scene called {name!r} in the project: a cutscene happens in one of its scenes", "scene",
         "scene-unknown")
    return ctx.scene_numbers[name]


def room_number(rooms, name, scene):
    for k, r in enumerate(rooms):
        if isinstance(r, dict) and r.get("name", f"room{k}") == name:
            return k
    raise MakerError(f"scene {scene!r} has no room called {name!r}", "room", "room-unknown")


def spot_of(room):
    """Where a cutscene put in a room stands (unseen): its grid's corner, or its box's middle, on its floor"""
    floor = room.get("floor", 0) if isinstance(room.get("floor", 0), (int, float)) else 0
    if isinstance(room.get("box"), list) and len(room.get("box")) == 4:
        x0, z0, x1, z1 = room.get("box")
        return [(x0 + x1) // 2, floor, (z0 + z1) // 2]
    if isinstance(room.get("at"), list) and len(room.get("at")) == 2:
        x, z = room.get("at")
        cell = room.get("cell", 100)
        return [x + cell // 2, floor, z + cell // 2]
    return [0, floor, 0]


def put_cutscene(ctx, item, where):
    """A cutscene its room plays (put there by prepare): the actor, its params its record's index"""
    return ctx.runtime.actor("ACTOR_EN_MAKER_CUTSCENE"), item.get("cutscene"), 0


def index_of(ctx, name, where, key="cutscene"):
    """A cutscene named by an event: its record's index"""
    need(name in getattr(ctx, "cutscene_index", {}), f"{where}: there's no cutscene called {name!r} in the project",
         key, "cutscene-unknown")
    return ctx.cutscene_index[name]


# ------------------------------------------------------------------------------------------------------------- writing

def signed16(n):
    return n - 0x10000 if n >= 0x8000 else n


def look_of(w, who):
    return "link" if who == w.v("LINK") else w.ctx.cutscene_looks.get(who, "man")


def animation_of(w, who, clip, where):
    """An act's animation: the library's entry of Link's, or of the person's look's"""
    look = look_of(w, who)
    name = clip.get("act")
    need(look != "model", f"{where}: a person who is one of the game's models plays the model's own animations, none of "
         "the library's", "act", "anim-unknown")
    need(w.rt.animations, f"{where}: this runtime has no animation library (build it again)", "act", "runtime-old")
    found = w.rt.animation(look, name)
    if found is None:
        examples = ", ".join(a["name"] for a in w.rt.animations_of(look)[:6])
        whose = "Link's" if look == "link" else f"the {look.replace('_', ' ')}'s"
        need(False, f"{where}: {name!r} isn't one of {whose} animations (such as {examples}: the editor lists them all)",
             "act", "anim-unknown")
    return found


def act_seconds(w, who, clip, where):
    """An act's length by default: its animation's frames it plays at its speed (a held one or a loop: none, the
    kind's)"""
    try:
        found = animation_of(w, who, clip, where)
    except MakerError:
        return None
    speed, first, last = clip.get("speed", 1), clip.get("first_frame", 0), clip.get("last_frame", found["frames"] - 1)
    if not isinstance(speed, (int, float)) or speed <= 0 or clip.get("loop", found.get("loop", False)) or \
            not all(isinstance(n, int) and not isinstance(n, bool) for n in (first, last)) or last < first:
        return None
    return min(300.0, round((last - first + 1) / FRAMES_A_SECOND / speed, 2))


def pose_key(w, key, length, straight, where):
    """A pose key's record, its frame into its clip, and whether it moves or turns them"""
    need(isinstance(key, dict), f"{where}: a key is {{\"at\": seconds, \"bends\": {{...}}}}", code="pose-keys")
    at_frame = frames(key.get("at", 0), where, "at")
    need(at_frame <= length, f"{where}: a key is within its clip (its at is at most the clip's seconds)", "at",
         "pose-keys")
    ease = choice(key, "ease", KEY_EASES, "smooth", where)
    ease_n = w.v("EASE_STEP") if ease == "step" else w.v("EASE_" + ease.upper())
    move = key.get("move", [0, 0, 0])
    need(isinstance(move, (list, tuple)) and len(move) == 3 and
         all(isinstance(n, (int, float)) and not isinstance(n, bool) and abs(n) <= MOVE_MAX for n in move),
         f"{where}: its move is [left, up, forward], each -{MOVE_MAX} to {MOVE_MAX}", "move", "pose-move")
    left, up, forward = (int(round(n)) for n in move)
    spin = number(key, "spin", 0, -SPIN_MAX, SPIN_MAX, where)
    flip = number(key, "flip", 0, -SPIN_MAX, SPIN_MAX, where)
    rec = key_record(at_frame, ease_n, bend_values(key.get("bends", {}), where), up, straight,
                     (left, 0, forward),
                     spin & 0xFFFF, flip)
    return rec, at_frame, bool(left or forward or spin)


def key_record(at_frame, ease, values, lift=0, straight=0, spot=(0, 0, 0), yaw=0, flip=0):
    """A ModMakerPoseKeyRec"""
    return struct.pack(">hBB45hhBB3hHh", at_frame, ease, 0, *values, lift, straight, 0, *spot, yaw, flip)


def bend_values(bends, where):
    """A pose's bends as the pose layer has them (mod_pose.h): every joint's three, binary angles"""
    need(isinstance(bends, dict), f"{where}: its bends are {{joint: [a, b, c], ...}}", "bends")
    values = []
    for j in JOINTS:
        b = bends.get(j, [0, 0, 0])
        with at("bends", j):
            need(isinstance(b, (list, tuple)) and len(b) == 3 and
                 all(isinstance(n, (int, float)) and not isinstance(n, bool) and -180 <= n <= 180 for n in b),
                 f"{where}: joint {j}'s bend is three angles in degrees, each -180 to 180", None, "pose-bend")
        a0, a1, a2 = b
        if j in JOINTS_BACKWARD:
            a0 = -a0
        values += [signed16(angle(a0)), signed16(angle(a1)), signed16(angle(a2))]
    for j in bends:
        need(j in JOINTS, f"{where}: {j!r} isn't a joint of the rig (one of {', '.join(JOINTS)})", "bends",
             "pose-bend")
    return values


def finish(ctx):
    if not getattr(ctx, "cutscene_index", None):
        return
    rt = ctx.runtime
    for i, cs in enumerate(ctx.project.get("cutscenes") or []):
        with guard("cutscenes", i, topic="cutscene"):
            write(ctx, rt, i, cs)


def frames(seconds, where, key, lo=0.0, hi=300.0):
    need(isinstance(seconds, (int, float)) and not isinstance(seconds, bool),
         f"{where}: its {key} is a number of seconds", key)
    need(lo <= seconds <= hi, f"{where}: its {key} is {lo:g} to {hi:g} seconds", key)
    return int(round(seconds * FRAMES_A_SECOND))


def pos(v, where, key):
    need(isinstance(v, (list, tuple)) and len(v) == 3 and
         all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v),
         f"{where}: its {key} is [x, y, z]", key, "pos-form")
    need(all(-32768 <= n <= 32767 for n in v), f"{where}: its {key} is outside the game's world", key, "pos-form")
    return tuple(int(round(n)) for n in v)


def angle(deg):
    return int(round(deg * 0x10000 / 360.0)) & 0xFFFF


def number(item, key, default, lo, hi, where):
    v = item.get(key, default)
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi,
         f"{where}: its {key} is {lo} to {hi}", key)
    return int(round(v))


def choice(item, key, options, default, where):
    v = item.get(key, default)
    need(v in options, f"{where}: its {key} is one of {', '.join(str(o) for o in options)}", key)
    return v


class Writer:
    """One cutscene's clips, as records"""

    def __init__(self, ctx, rt, cs, scene):
        self.ctx, self.rt, self.cs, self.scene = ctx, rt, cs, scene
        self.clips = []  # (start, record)
        self.keys = []   # its pose and puppet clips' keys' records, in order
        self.cast = set()  # the people it moves or gives words to

    def v(self, name):
        # (the manifest's numbers are written as u32: Link's and no one's, -1 and -2, read back as themselves)
        n = self.rt.value(f"EN_MAKER_CUTSCENE_{name}")
        return n - (1 << 32) if n >= 1 << 31 else n

    def who(self, ref, where, key="who", link=True):
        if ref == "link":
            need(link, f"{where}: Link can't be {key} here", key, "cutscene-who")
            return self.v("LINK")
        need(isinstance(ref, str), f"{where}: who it is is \"link\" or a person's name", key, "cutscene-who")
        got = self.ctx.cutscene_people.get((self.scene, ref))
        need(got is not None, f"{where}: there's no person called {ref!r} in scene {self.scene!r} (a person's "
                              "\"name\")", key, "cutscene-who")
        return got

    def message(self, name, where, wait, length):
        """A message's id: with no wait, a copy that closes itself after `length` frames"""
        text = self.ctx.text
        if wait:
            return text.id(name, where)
        need(isinstance(name, str) and name in (self.ctx.project.get("text") or {}),
             f"{where}: there's no message called {name!r} in the project's text", "text", "message-unknown")
        msg = self.ctx.project.get("text")[name]
        msg = dict(msg) if isinstance(msg, dict) else {"text": msg}
        need(isinstance(msg.get("text"), str), f"{where}: message {name!r} has no text", "text")
        own = f"cutscene {self.cs}: {name} ({length})"
        if own not in text.messages:
            text.add(own, dict(msg, text=msg.get("text") + "{fade:%d}" % max(1, min(length, 0x7FFF)), next=None))
        return text.id(own, where)

    def add(self, start, length, kind, op, ease=0, flag=0, who=None, value=0, a=(0, 0, 0), b=(0, 0, 0), c=(0, 0, 0),
            d=(0, 0, 0), rgb=(0, 0, 0), extra=0):
        need(len(self.clips) < self.v("CLIPS"), f"cutscene {self.cs!r} has more than {self.v('CLIPS')} clips",
             code="too-many-clips")
        who = self.v("NOBODY") if who is None else who
        if kind in (self.v("ACTOR"), self.v("WORDS")) and who >= 0:
            self.cast.add(who)
        rec = struct.pack(">hhBBBBhH3h3h3h3h3BB", start, length, kind, op, ease, flag, who, value & 0xFFFF,
                          *a, *b, *c, *d, *rgb, extra)
        self.clips.append((start, len(self.clips), rec))


def write(ctx, rt, i, cs):
    name = cs.get("name", f"cutscene{i}")
    where = f"cutscene {name!r}"
    si = scene_number(ctx, cs.get("scene"))
    scene = ctx.project["scenes"][si]
    sname = scene.get("name", f"scene{si}")
    tr = ctx.scenes.get(sname)
    room = None
    if tr is not None:
        with at("room"):
            room = tr.room(cs.get("room"), where, None)
    w = Writer(ctx, rt, name, sname)
    end = 0
    tracks = cs.get("tracks") or []
    need(isinstance(tracks, list), f"{where}: its tracks are a list", "tracks")
    for t, track in enumerate(tracks):
        with guard("tracks", t, topic="track"):
            need(isinstance(track, dict), f"{where}: a track is {{\"kind\": ..., \"clips\": [...]}}", code="track-form")
            kind = choice(track, "kind", KINDS, None, f"{where}, track {t}")
            if track.get("muted"):
                continue
            clips = track.get("clips") or []
            need(isinstance(clips, list), f"{where}, track {t}: its clips are a list", "clips")
            who = None
            if kind == "actor":
                with at("who"):
                    who = w.who(track.get("who"), f"{where}, track {t}", None)
            for k, clip in enumerate(clips):
                with guard("clips", k, topic="clip"):
                    end = max(end, write_clip(w, kind, who, clip, f"{where}, track {t}, clip {k}"))
    length = end
    if cs.get("seconds") is not None:
        length = frames(cs.get("seconds"), where, "seconds", 0.5)
    length = max(length, FRAMES_A_SECOND // 2)
    need(length <= rt.value("EN_MAKER_CUTSCENE_FRAMES_MAX"), f"{where}: a cutscene lasts at most "
         f"{rt.value('EN_MAKER_CUTSCENE_FRAMES_MAX') // FRAMES_A_SECOND} seconds", "seconds")
    if not any(c for c in w.clips):
        warn(f"{where}: it has no clips yet: it shows nothing but a still camera", "tracks", "cutscene-empty")
    if len(w.cast) > w.v("PEOPLE"):
        warn(f"{where}: it moves or gives words to {len(w.cast)} people, and the game moves {w.v('PEOPLE')} besides "
             "Link: the last to come in stand still", "tracks", "cutscene-cast")
    # Its clips in the order they begin (the runtime's: the latest camera clip begun holds the camera)
    first = len(ctx.tables[ctx.value("MOD_MAKER_TABLE_CLIPS")][1])
    for _, _, rec in sorted(w.clips):
        ctx.record("MOD_MAKER_TABLE_CLIPS", rec)
    first_key = 0
    if w.keys:
        first_key = len(ctx.tables[ctx.value("MOD_MAKER_TABLE_POSE_KEYS")][1])
        need(first_key + len(w.keys) <= 0xFFFF, "the project's cutscenes have more than 65535 pose keys (each stop "
             "motion picture is one for each doll it moves)", "tracks", "too-many-keys")
        for rec in w.keys:
            ctx.record("MOD_MAKER_TABLE_POSE_KEYS", rec)
    plays = cs.get("plays", "event")
    door, radius = (0, 0, 0), 0
    if plays == "event":
        mode = w.v("PLAYS_EVENT")
    elif plays == "enter":
        mode = w.v("PLAYS_ENTER")
    else:
        mode = w.v("PLAYS_DOOR")
        k = plays.get("door")
        with at("plays", "door"):
            way = next((x for x in (tr.ways if tr else []) if x.k == k), None)
            need(way is not None, f"{where}: scene {sname!r} has no door {k!r} (its doors by their place, from 0)",
                 code="cutscene-door")
            need(room is None or room in (way.a, way.b), f"{where}: door {k} isn't one of room {room.name!r}'s",
                 code="cutscene-door")
        door, radius = way.pos(), DOOR_RADIUS
    flags = 0
    seen = None
    if cs.get("once", True):
        flags |= w.v("ONCE")
        seen = f"cutscene:{name}"
    if cs.get("skip", True):
        flags |= w.v("SKIP")
    rec = struct.pack(">HHHBB", first, len(w.clips), length, mode, flags)
    rec += ctx.flag_bytes(seen, where)
    rec += struct.pack(">3hHHH", *door, radius, first_key, len(w.keys))
    index = ctx.record("MOD_MAKER_TABLE_CUTSCENES", rec)
    need(index == i, f"internal: cutscene {name!r} is record {index}, not {i}")


def write_puppets(w, clip, start, where):
    """A stop motion film's records: a puppet clip for each doll, its keys only the pictures that change it. The film's
    length in frames"""
    v = w.v
    each = number(clip, "each", 3, 1, EACH_MAX, where)
    pictures = clip.get("pictures")
    need(isinstance(pictures, list) and pictures, f"{where}: a stop motion film has its pictures: [{{\"dolls\": "
         "{...}}, ...]", "pictures", "puppet-pictures")
    dolls = {}  # who -> [(frame, values, lift, spot, yaw)], a new one only where it changes
    length = 0
    for n, picture in enumerate(pictures):
        with at("pictures", n):
            here = f"{where}, picture {n + 1}"
            need(isinstance(picture, dict) and isinstance(picture.get("dolls"), dict),
                 f"{here}: a picture is {{\"dolls\": {{who: ...}}}}", None, "puppet-pictures")
            for name, doll in picture.get("dolls").items():
                with at("dolls", name):
                    who = w.who(name, here, None)
                    need(isinstance(doll, dict), f"{here}: a doll is {{\"pos\": [x, y, z], \"bends\": {{...}}}}", None,
                         "puppet-pictures")
                    stance = (bend_values(doll.get("bends", {}), here),
                              number(doll, "lift", 0, -LIFT_MAX, LIFT_MAX, here), pos(doll.get("pos"), here, "pos"),
                              angle(number(doll, "yaw", 0, -3600, 3600, here)))
                    keys = dolls.setdefault(who, [])
                    if not keys or keys[-1][1:] != stance:
                        keys.append((length, *stance))
            length += each * number(picture, "hold", 1, 1, PICTURE_HOLDS, here)
            need(start + length <= v("FRAMES_MAX"), f"{here}: a cutscene lasts at most "
                 f"{v('FRAMES_MAX') // FRAMES_A_SECOND} seconds", None, "puppet-long")
    need(dolls, f"{where}: its pictures have no dolls", "pictures", "puppet-pictures")
    for who, keys in dolls.items():
        first = keys[0][0]
        need(len(w.keys) + len(keys) <= v("KEYS"), f"cutscene {w.cs!r} has more than {v('KEYS')} pose keys",
             "pictures", "too-many-keys")
        w.add(start + first, length - first, v("ACTOR"), v("DO_PUPPET"), who=who, value=len(w.keys),
              a=(len(keys), 0, 0))
        w.keys += [key_record(frame - first, v("EASE_STEP"), values, lift, w.rt.value("MODPOSE_STRAIGHT"), spot, yaw)
                   for frame, values, lift, spot, yaw in keys]
    return length


def write_clip(w, kind, who, clip, where):
    """A clip's record: the frame it ends on"""
    need(isinstance(clip, dict), f"{where}: a clip is {{\"at\": seconds, ...}}", code="clip-form")
    start = frames(clip.get("at", 0), where, "at")
    key = kind
    if kind == "camera":
        key = "camera"
    elif kind in ("actor", "screen", "sound"):
        key = clip.get("do")
    elif kind == "puppet":
        return start + write_puppets(w, clip, start, where)
    seconds = clip.get("seconds", SECONDS.get(key, 1.0))
    if kind == "actor" and key == "act" and clip.get("seconds") is None:
        # An act lasts its animation by default (at its speed), once it's known whose it is
        seconds = act_seconds(w, who, clip, where) or seconds
    length = frames(seconds, where, "seconds")
    v = w.v
    if kind == "camera":
        shot = choice(clip, "shot", SHOTS, "still", where)
        ease = v("EASE_" + choice(clip, "ease", EASES, "smooth", where).upper())
        flag = v("GLIDE") if clip.get("glide") else 0
        zoom = clip.get("zoom")
        if zoom is not None:
            zoom = number(clip, "zoom", 60, ZOOM_MIN, ZOOM_MAX, where)
        entry = {}
        if shot in ("still", "move"):
            entry["a"] = pos(clip.get("eye"), where, "eye")
            entry["b"] = pos(clip.get("look"), where, "look")
            need(entry["a"] != entry["b"], f"{where}: the camera's eye and what it looks at are one spot", "look")
            if shot == "move":
                entry["c"] = pos(clip.get("to_eye", clip.get("eye")), where, "to_eye")
                entry["d"] = pos(clip.get("to_look", clip.get("look")), where, "to_look")
                need(entry["c"] != entry["d"], f"{where}: where it moves to, its eye and look are one spot", "to_look")
        elif shot == "orbit":
            entry["b"] = pos(clip.get("look"), where, "look")
            entry["a"] = (number(clip, "distance", 300, 20, 4000, where), number(clip, "height", 120, -2000, 2000, where),
                         0)
            entry["value"] = angle(number(clip, "from", 0, -3600, 3600, where))
            entry["c"] = (number(clip, "turn", 90, -3600, 3600, where), 0, 0)
        elif shot == "follow":
            entry["who"] = w.who(clip.get("who", "link"), where)
            entry["a"] = (number(clip, "distance", 200, 20, 2000, where), number(clip, "height", 80, -1000, 1000, where),
                         number(clip, "side", 0, -1000, 1000, where))
            entry["b"] = (0, number(clip, "look_up", 40, -500, 500, where), 0)
        elif shot == "face":
            entry["who"] = w.who(clip.get("who", "link"), where)
            entry["a"] = (number(clip, "distance", 90, 20, 1000, where), number(clip, "height", 0, -300, 300, where), 0)
        else:
            entry["who"] = w.who(clip.get("who", "link"), where)
            entry["value"] = w.who(clip.get("with"), where, "with")
            need(entry["value"] != entry["who"], f"{where}: a two-shot is of two people", "with")
            entry["a"] = (0, number(clip, "height", 60, -500, 1000, where), 0)
        w.add(start, length, v("CAMERA"), v("SHOT_" + shot.upper()), ease=ease, flag=flag, extra=zoom or 0, **entry)
    elif kind == "words":
        wait = bool(clip.get("wait", True))
        with at("text"):
            need(clip.get("text") is not None, f"{where}: its words are a message of the project's text", None,
                 "message-unknown")
        talker = clip.get("who")
        who = None if talker is None else w.who(talker, where)
        msg = w.message(clip.get("text"), where, wait, length)
        w.add(start, length, v("WORDS"), 0, flag=v("WAIT") if wait else 0, who=who, value=msg)
    elif kind == "actor":
        do = choice(clip, "do", DOES, None, where)
        entry, flag = {}, 0
        if do == "walk":
            entry["a"] = pos(clip.get("to"), where, "to")
            flag = v("RUN") if clip.get("run") else 0
        elif do == "turn":
            entry["value"] = angle(number(clip, "yaw", 0, -3600, 3600, where))
        elif do == "face":
            toward = clip.get("toward")
            if isinstance(toward, (list, tuple)):
                entry["a"] = pos(toward, where, "toward")
                flag = v("SPOT")
            else:
                entry["value"] = w.who(toward, where, "toward")
                need(entry["value"] != who, f"{where}: someone faces someone else", "toward")
        elif do == "place":
            entry["a"] = pos(clip.get("to"), where, "to")
            entry["value"] = angle(number(clip, "yaw", 0, -3600, 3600, where))
        elif do == "act":
            found = animation_of(w, who, clip, where)
            n = found["frames"]
            speed = clip.get("speed", 1)
            need(isinstance(speed, (int, float)) and not isinstance(speed, bool) and 0 <= speed <= SPEED_MAX,
                 f"{where}: its speed is 0 to {SPEED_MAX} (1 the game's, 0 holds its first frame)", "speed")
            first = number(clip, "first_frame", 0, 0, n - 1, where)
            last = clip.get("last_frame")
            if last is not None:
                last = number(clip, "last_frame", n - 1, first, n - 1, where)
            addr = found["addr"]
            entry["a"] = (signed16(addr >> 16), signed16(addr & 0xFFFF), first)
            entry["b"] = (-1 if last is None else last, int(round(speed * 100)), number(clip, "blend", 5, 0, BLEND_MAX,
                                                                                      where))
            flag = v("LOOP") if clip.get("loop", found.get("loop", False)) else 0
        else:
            keys = clip.get("keys")
            need(isinstance(keys, list) and keys, f"{where}: a pose has its keys: [{{\"at\": seconds, \"bends\": "
                 "{...}}, ...]", "keys", "pose-keys")
            need(len(w.keys) + len(keys) <= v("KEYS"), f"cutscene {w.cs!r} has more than {v('KEYS')} pose keys",
                 "keys", "too-many-keys")
            entry["value"] = len(w.keys)
            entry["a"] = (len(keys), 0, 0)
            last, moves = -1, False
            exact = w.rt.value("MODPOSE_STRAIGHT") if clip.get("exact") else 0
            hold = bool(clip.get("hold"))

            def eased(k):  # (an exact pose's first key is what they play, and its last, unless it holds or is alone)
                return len(keys) < 3 or not (k == 0 or (k == len(keys) - 1 and not hold))
            for k, key in enumerate(keys):
                with at("keys", k):
                    rec, at_frame, moved = pose_key(w, key, length, exact if eased(k) else 0, f"{where}, key {k}")
                    need(at_frame > last, f"{where}, key {k}: a key comes after the one before it", "at", "pose-keys")
                    last, moves = at_frame, moves or moved
                    w.keys.append(rec)
            flag = (v("HOLD") if hold else 0) | (v("MOVES") if moves else 0)
        w.add(start, length, v("ACTOR"), v("DO_" + do.upper()), flag=flag, who=who, **entry)
    elif kind == "screen":
        do = choice(clip, "do", SCREENS, None, where)
        entry = {}
        if do in ("fade_out", "fade_in", "flash"):
            color = clip.get("color", [255, 255, 255] if do == "flash" else [0, 0, 0])
            need(isinstance(color, (list, tuple)) and len(color) == 3 and
                 all(isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 255 for n in color),
                 f"{where}: its color is [red, green, blue], each 0 to 255", "color")
            entry["rgb"] = tuple(color)
            need(length > 0 or do != "fade_out", f"{where}: a fade takes some time", "seconds")
        else:
            entry["value"] = number(clip, "strength", 10 if do == "shake" else 4, 1, STRENGTH_MAX, where)
        w.add(start, length, v("SCREEN"), v(do.upper()), **entry)
    else:
        do = choice(clip, "do", SOUND_DOES, None, where)
        entry = {}
        if do == "music":
            with at("song"):
                need(clip.get("song") is not None, f"{where}: its song is an NA_BGM_ name", None, "song-unknown")
                entry["value"] = w.ctx.sequence(clip.get("song"), where)
            op = v("MUSIC")
        elif do == "silence":
            op = v("SILENCE")
        else:
            sound = choice(clip, "sound", SOUNDS, None, where)
            need(w.rt.has(sound), f"{where}: this runtime doesn't know {sound} (build it again)", "sound",
                 "runtime-old")
            entry["value"] = w.rt.value(sound)
            op = v("SFX")
        w.add(start, length, v("SOUND"), op, **entry)
    return start + length
