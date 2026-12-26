"""
The project file's format as a JSON Schema (draft 2020-12): what makerkit reads, each value with a description the app
can show as a hint. Written here, from the parts' own tables (a menu's choices are its part's), into maker/schema/ by
`python3 -m makerkit schema --write ../schema` (one file a part, joined by relative $refs; nothing in them is from the
game or a build: an actor, an object, a song or a scene of the game's is its name's pattern, never a list of them,
which is the runtime's manifest's). `--check DIR` says whether DIR holds this; maker/tests/ checks that maker/schema/
does, that every sample keeps to it, and that every key makerkit reads is in it and every key in it is read.

A room's shape, a way's and a spawn's are room.schema.json's: a box room or a room on a grid, makerkit/rooms.py's
vocabulary (its notes are the spec), its menus rooms.py's own tables.

A check warns of every key the schema hasn't (`warn_unknown`: "unknown-key", with its path), and `validate` is a small
validator of the subset of the draft this schema uses (type, enum, const, pattern, minimum, maximum, minItems,
maxItems, minLength, properties, patternProperties, additionalProperties, required, items, $ref, anyOf, oneOf, allOf,
if, then, else): standard library only, so it runs in the browser as the rest of makerkit does.
"""

import json
import re

from . import fights, formats, oot_songs, project, rooms, setpieces, text
from .base import at, warn
from .parts import (boss, creatures, cutscenes, fight, items as items_part, link, models, people, places, props,
                    puzzles, things)

DIALECT = "https://json-schema.org/draft/2020-12/schema"


# ------------------------------------------------------------------------------------------------------------- pieces

def obj(desc, props, required=(), extra=False):
    """An object of these keys (their descriptions the app's hints), and no other"""
    out = {"type": "object", "description": desc, "properties": props}
    if required:
        out["required"] = list(required)
    if not extra:
        out["additionalProperties"] = False
    return out


def one_of(desc, *alts):
    return {"description": desc, "anyOf": list(alts)}


def enum(desc, values, default=None):
    out = {"description": desc, "enum": list(values)}
    if default is not None:
        out["default"] = default
    return out


def integer(desc, lo=None, hi=None, default=None, kind="integer"):
    out = {"type": kind, "description": desc}
    if lo is not None:
        out["minimum"] = lo
    if hi is not None:
        out["maximum"] = hi
    if default is not None:
        out["default"] = default
    return out


def number(desc, lo=None, hi=None, default=None):
    return integer(desc, lo, hi, default, "number")


def boolean(desc, default=False):
    return {"type": "boolean", "description": desc, "default": default}


def string(desc, pattern=None, min_length=None):
    out = {"type": "string", "description": desc}
    if pattern:
        out["pattern"] = pattern
    if min_length:
        out["minLength"] = min_length
    return out


def array(desc, item, lo=None, hi=None):
    out = {"type": "array", "description": desc, "items": item}
    if lo is not None:
        out["minItems"] = lo
    if hi is not None:
        out["maxItems"] = hi
    return out


def ref(where, desc=None):
    out = {"$ref": where}
    if desc:
        out["description"] = desc
    return out


def numbers(desc, n):
    return {"type": "array", "description": desc, "items": {"type": "number"}, "minItems": n, "maxItems": n}


C = "common.schema.json#/$defs/"
POS = ref(C + "pos", "Where it is: [x, y, z] in the game's units (a step is about 40, Link about 50 tall)")
YAW = ref(C + "yaw", "The way it faces, in degrees: 0 faces +z, 90 faces +x")
NAMED = {"description": "A name, or a number", "type": ["string", "integer"]}


def flag_ref(desc):
    return ref(C + "flag", desc)


def message(desc):
    return ref(C + "message", desc)


def entrance(desc):
    return ref(C + "entrance", desc)


def switch(desc):
    return ref(C + "switchFlag", desc)


def single(desc, key, lo, hi):
    return obj(desc, {key: integer(f"{lo} to {hi}", lo, hi)}, [key])


COMMON = {
    "description": "Pieces every part's values share",
    "$defs": {
        "pos": numbers("[x, y, z] in the game's units", 3),
        "yaw": number("Degrees: 0 faces +z, 90 faces +x", default=0),
        "color": {"type": "array", "description": "[red, green, blue], each 0 to 255",
                  "items": integer("0 to 255", 0, 255), "minItems": 3, "maxItems": 3},
        "message": string("A message of the project's \"text\", by its name"),
        "flag": one_of("A flag: a project flag's name, or one of the scene's own",
                       string("A project flag's name (its \"flags\")"),
                       single("A switch flag of the scene", "switch", 0, 0x7F),
                       single("A chest flag of the scene", "chest", 0, 0x1F),
                       single("A collectible flag of the scene", "collectible", 0, 0x7F),
                       single("A room's cleared flag", "cleared", 0, 0x1F)),
        "switchFlag": one_of("A switch flag of the scene: a number, or {\"switch\": n}", integer("0 to 127", 0, 0x7F),
                             single("A switch flag of the scene", "switch", 0, 0x7F)),
        "entrance": one_of("Where it leads",
                           enum("Back out the way Link came in", ["back"]),
                           obj("A spawn of a scene of the project's", {
                               "scene": string("The scene's name"),
                               "spawn": integer("Its spawn (where Link comes in)", 0, rooms.SPAWNS_MAX - 1, 0)},
                           ["scene"]),
                           obj("An entrance of the game's", {
                               "game": string("Its ENTR_SCENE_ name without the prefix (SOUTH_CLOCK_TOWN)",
                                              "^[A-Z0-9_]+$"),
                               "spawn": integer("Its spawn", 0, rooms.SPAWNS_MAX - 1, 0)}, ["game"])),
        "actor": string("An actor of the game's or the runtime's, by its ACTOR_ name", "^ACTOR_[A-Z0-9_]+$"),
        "object": string("An object of the game's or the runtime's, by its OBJECT_ name",
                         "^(OBJECT|GAMEPLAY)_[A-Z0-9_]+$"),
        "song": {"description": "A song of the game's by its NA_BGM_ name, or one of Ocarina of Time's (null: none)",
                 "anyOf": [string("NA_BGM_ name", "^NA_BGM_[A-Z0-9_]+$"),
                           enum("One of Ocarina of Time's (whoever plays it needs their own ROM of it for it)",
                                [s["id"] for s in oot_songs.songs()["songs"]]), {"type": "null"}]},
        "gi": string("One of the game's items by its get-item name (GI_RUPEE_RED, GI_HEART_PIECE...)",
                     "^GI_[A-Z0-9_]+$"),
        "item": string("An ITEM: one of the game's by its GI_ name, or one of the project's \"items\" by its id or "
                       "name"),
        "time": string("A time of day, \"H:MM\" (\"6:00\", \"18:30\")", "^[0-9]{1,2}:[0-9]{2}$"),
    },
}

# ------------------------------------------------------------------------------------------------------------- rooms

PUT_COMMON = {
    "kind": string("What it is: a kind one of the runtime's parts puts in a room"),
    "name": string("Its name: the app's and the play test's, and a cutscene's for a person (who)"),
    "pos": POS,
    "cell": ref("room.schema.json#/$defs/cell", "Or its cell, in a room on a grid: its middle, on its floor"),
    "yaw": YAW,
    "on": enum("Where it is: on its cell's floor, or on the wall its back is to (the first beside its cell, with no yaw)",
               rooms.PLACES, "floor"),
    "raise": number("How high over its floor it is (on the wall: 60 unless it says, a creature 20)", -2000,
                    2000),
    "half_days": integer("The half-days it's there (the game's HALFDAYBIT_ bits; 0: always)", 0, 0xFFFF, 0),
}
PATH = {
    "path": array("Where it goes from its place, point after point: each a cell of its room, [column, row], or a spot, "
                  "[x, y, z]", array("A cell or a spot", number("A number"), 2, 3), 1, rooms.PATH_POINTS),
    "round": boolean("From its path's last point on to its place, round and round (else back the way it came)"),
}
PUT_KINDS = {}  # kind -> (its file, its definition)


def kinds(file, defs):
    """A part's kinds of thing put in a room (their definitions)"""
    for kind in defs:
        PUT_KINDS[kind] = file
    return defs


def put_kind(desc, props, required=()):
    """A kind of thing put in a room: its own keys and every put's"""
    return obj(desc, dict(PUT_COMMON, **props), ("kind",) + tuple(required))


CELL = array("[column, row] of a cell of its room's grid (a thing on it stands in its middle, on its floor)",
             integer("From 0: columns from the west, rows from the north"), 2, 2)
GAMES = ("One of the games' own floors, walls and ceilings (mm:woodfall_temple/floor_1, oot:forest_temple/wall_3: "
         "makerkit/mm_textures.json and oot_textures.json; for Ocarina's, whoever plays it needs their own ROM of it)")
GAMES_FORM = "^(mm|oot):[a-z_]+/[a-z]+_[0-9]+$"
LOOK = one_of("A look: a plain colour, one of the kit's textures by name, or a texture and the colour it comes out",
              ref(C + "color", "A plain colour"),
              enum("One of the kit's still textures (texkit's: made by it, never taken from the ROM)",
                   rooms.texkit.TILED_TEXTURES),
              string(GAMES, GAMES_FORM),
              obj("A texture and its colour", {
                  "texture": one_of("The texture", enum("One of the kit's", rooms.texkit.TILED_TEXTURES),
                                    string(GAMES, GAMES_FORM)),
                  "color": ref(C + "color", "The colour it comes out on average (one of the games': a tint over its own "
                                            "colours, white for none)"),
                  "size": integer("How many units across one texture (one of the games': its own unless it's said)", 32,
                                  1024, rooms.TEXTURE_SIZE)}))
HEIGHT = number("A height above its room's floor (world units, up)", -20000, 20000)
BRUSH = one_of(
    "What a letter of the room's cells is: a floor that high, \"pit\", or a brush",
    number("A floor this high above the room's floor", -20000, 20000),
    enum("A hole Link falls in and voids out", ["pit"]),
    obj("A brush: a floor, a pit, a ramp or stairs, maybe with water, its looks, its surface and an exit", {
        "floor": HEIGHT, "pit": boolean("No floor: Link falls in and voids out (he comes back where he came in)"),
        "slope": enum("A ramp rising toward n, s, e or w over its letter's whole run of cells (at most 3 up for 4 "
                      "along)", rooms.DIRS),
        "stairs": enum("A flight of steps (about 20 high) rising toward n, s, e or w over its letter's whole run",
                       rooms.DIRS),
        "from": number("A ramp's or stairs' height at the end it rises from", -20000, 20000),
        "to": number("A ramp's or stairs' height at its high end", -20000, 20000),
        "water": number("Water over the cell, its surface this high (60 or more over the floor to swim in; a floor "
                        f"beside it at most {rooms.CLIMB_OUT} over it, to climb out onto)", -20000, 20000),
        "look": ref("#/$defs/look", "Its floor's look"),
        "wall": ref("#/$defs/look", "The look of its sides: its cliffs, and the room's walls beside it"),
        "surface": enum("Its floor underfoot (ice: Link slides; hot: it burns)", rooms.SURFACES),
        "climb": boolean("Its sides can be climbed, as vines or a ladder"),
        "exit": entrance("Stepping on it, Link leaves by this")}))
PIECE_COMMON = {
    "piece": enum("What it is", rooms.PIECE_SIZES), "cell": CELL,
    "at": numbers("[x, z]: where it stands (or its cell)", 2), "yaw": YAW,
    "look": ref("#/$defs/look", "Its look (its kind's own, or the room's walls', by default)"),
    "seed": integer("Which of its kind's shapes (its place in the list by default)")}
PIECE_ABOUT = {"column": "A column", "broken_column": "A column snapped off", "block": "A block of stone",
               "wall": "A ruined wall along x", "arch": "An arch over a way, its two piers solid",
               "stairs": "A flight of steps rising toward its yaw's way", "spire": "A twisting spire",
               "hut": "A squat round hut",
               "obelisk": "A tapering stone needle", "pedestal": "A carved stand of stone",
               "statue": "A hooded watcher of stone, leaning on a sword", "fountain": "A fountain, water in its basin",
               "well": "A round well under a small roof (roof 0: none)", "pavilion": "A ring of columns under a roof",
               "crystals": "Crystals growing out of the floor", "boulder": "A boulder",
               "tree": "A tree (leaves 0: a dead one)", "mushroom": "A giant mushroom",
               "fence": "A wooden fence along x", "lamp": "A lamp on a post", "table": "A wooden table",
               "bookcase": "A bookcase, full, its front toward its yaw's way"}


def piece(kind):
    sizes = {k: number(f"Its {k} ({lo} to {hi})", lo, hi, default)
             for k, (default, lo, hi) in rooms.PIECE_SIZES[kind].items()}
    # (a kind with looks of its own says them: the editor shows them where none is set)
    own = setpieces.LOOKS.get(kind, (None, None))
    common = dict(PIECE_COMMON, look=dict(PIECE_COMMON["look"], default=own[0])) if own[0] else PIECE_COMMON
    second = {"second": ref("#/$defs/look", f"The look of {setpieces.SECOND[kind]} (one of its kind's own by default)")} \
        if kind in setpieces.SECOND else {}
    if second:
        second["second"]["default"] = own[1]
    return obj(f"{PIECE_ABOUT[kind]}: a ready piece with its collision, on a flat, dry cell of its room",
               dict(common, **second, **sizes), ["piece"])


ROOM_COMMON = {
    "name": string("Its name (doors and spawns name it)"),
    "floor": number("Its floor's height: every height in the room is from it", -20000, 20000, 0),
    "height": number("Its walls' height over its floor: its ceiling's", rooms.HEIGHT_MIN, rooms.HEIGHT_MAX,
                     rooms.HEIGHT_DEFAULT),
    "kind": enum("Its kind (its scene's by default)", rooms.KINDS),
    "ceiling": boolean("Whether it has a ceiling (none: open to the sky)", True),
    "exits": array("Pads on its floor that take Link out of the scene", obj("An exit pad", {
        "box": numbers("[x0, z0, x1, z1] inside the room", 4),
        "to": entrance("Where it leads (\"back\" by default)")}, ["box"])),
    "put": array("What's put in it", ref("put.schema.json")),
}
ROOM = {
    "description": "A room of a project's scene (makerkit/rooms.py: its notes are the whole vocabulary), a way between "
                   "two rooms and a spawn",
    "$defs": {
        "room": one_of("A room: a box, or drawn on a grid", ref("#/$defs/boxRoom"), ref("#/$defs/gridRoom")),
        "boxRoom": obj("A box room: one level, a floor, four walls and a ceiling", dict(ROOM_COMMON, **{
            "box": numbers(f"[x0, z0, x1, z1]: its floor's corners ({rooms.ROOM_MIN} to {rooms.ROOM_MAX} wide and "
                           "deep); two box rooms joined by a door stand 40 apart", 4),
            "floor_color": ref(C + "color", "Its floor's colour"),
            "wall_color": ref(C + "color", "Its walls' colour")}), ["box"]),
        "gridRoom": obj("A room drawn on a grid: its cells, row by row, each letter a brush of its legend", dict(
            ROOM_COMMON, **{
                "at": numbers("[x, z]: its grid's north-west corner (its smallest x and z)", 2),
                "cell": integer("A cell's side", rooms.CELL_MIN, rooms.CELL_MAX, 100),
                "cells": array(f"Its plan, row by row from the north edge (-z), each row as long and each letter a key "
                               f"of its legend (\".\" or a space: no cell); at most {rooms.GRID_MAX} a side",
                               string("A row of cells, from the west"), 1, rooms.GRID_MAX),
                "legend": {"type": "object", "description": "What each letter of its cells is",
                           "additionalProperties": ref("#/$defs/brush")},
                "look": obj("Its looks: its floor's, its walls' and its ceiling's", {
                    k: ref("#/$defs/look", f"Its {k}'s look") for k in rooms.LOOKS}),
                "pieces": array("Ready pieces standing in it, with their collision", ref("#/$defs/piece"))}),
            ["cells", "legend"]),
        "brush": BRUSH,
        "look": LOOK,
        "cell": CELL,
        "piece": {"description": "A ready piece: its kind says which sizes it has", "type": "object",
                  "required": ["piece"], "properties": {"piece": enum("What it is", rooms.PIECE_SIZES)},
                  "allOf": [{"if": {"properties": {"piece": {"const": kind}}, "required": ["piece"]},
                             "then": ref(f"#/$defs/{kind}")} for kind in rooms.PIECE_SIZES]},
        **{kind: piece(kind) for kind in rooms.PIECE_SIZES},
        "way": obj("A way between two rooms that meet along a side", {
            "kind": enum("A knob door, a sliding shutter, the boss door (always locked by the boss key, opened from "
                         "its second room), a dark loading hall, or an opening with no door",
                         list(rooms.DOORWAYS) + list(rooms.WAYS), "door"),
            "rooms": array("[the room behind it, the room it faces]", NAMED, 2, 2),
            "at": one_of("Where on the rooms' shared wall (its middle by default)",
                         number("Its middle along the shared wall"), numbers("[x, z]: a spot it's nearest", 2)),
            "lock": one_of("What locks it", enum("Shut from its second room's side until that room's enemies are beaten (a shutter)",
                                                 ["clear"]),
                           single("Shut until a switch flag is set (a shutter)", "switch", 0, 0x7F),
                           single("Locked by a small key (the boss key for the boss door); the switch flag keeps it "
                                  "open once opened", "key", 0, 0x7F)),
            "wide": integer("A hall's or an opening's gap, wide", 40, max(rooms.WAY_WIDE_MAX.values())),
            "tall": integer("A hall's or an opening's gap, tall", rooms.WAY_TALL_MIN)}, ["rooms"]),
        "spawn": obj("A spawn: where Link comes in", {
            "room": NAMED, "cell": CELL, "pos": POS, "yaw": YAW,
            "mode": enum("How he comes in", rooms.SPAWN_MODES, "walk"),
            "name": string("Its name, upper case (the play test's)", "^[A-Z][A-Z0-9_]*$")}),
    },
}

COLOR_OR_OWN = {"description": "A colour, or null for its own", "anyOf": [ref(C + "color"), {"type": "null"}]}
MODEL = string("One of the game's models, by its id in the runtime's catalog (runtime.json's \"models\")", min_length=1)
MODEL_LOOK = obj("How a model looks (makerkit/parts/models.py): each its own by default", {
    "anim": string("Its animation, by name"),
    "speed": number("How fast it plays (1: its own)", 0, 10, 1.0),
    "play": enum("How it plays: over and over, once (it stays at its end), or held still at a frame", models.PLAYS,
                 "loop"),
    "frame": integer("The frame it starts (or is held) at", 0, default=0),
    "faces": array("A face for each of its places for one, by name (null: its first)",
                   {"type": ["string", "null"]}, 0, 6),
    "paints": array("A colour for each part of it that takes one", COLOR_OR_OWN, 0, 7),
    "tint": ref(C + "color", "A colour the whole of it is washed with"),
    "wash": number("How much (0: none, 1: all colour)", 0, 1, 0.5),
    "talk": string("A person's: its animation while they talk, by name")})

THINGS = {"description": "The things part (makerkit/parts/things.py)", "$defs": dict(kinds("things.schema.json", {
    "thing": put_kind("A thing: its look, motion and what touching it does", {
        "color": ref(C + "color", "A crystal's colour"),
        "model": ref("#/$defs/model", "Which of the game's models it is (none: a crystal)"),
        "model_look": ref("#/$defs/modelLook"),
        "scale": number("Its size (1: the usual)", 0.02, 10, 1.0),
        "stretch": array("[wide, tall, deep]: each side's size of its own, times its size", number("Times", 0.1, 10),
                         3, 3),
        "lean": array("[forward, sideways]: how it leans, in degrees", number("Degrees", -180, 180), 2, 2),
        "raise": number("How far over the floor it's raised", -32767, 32767, 0),
        "shadow": boolean("Its shadow on the floor", True),
        "solid": enum("What of it is solid: nothing, a round post Link's kept off, or its whole box (he stands on it)",
                      things.SOLIDS, "none"),
        "hit": enum("What striking it does: nothing, it breaks, or it sets its flag", things.HITS, "none"),
        "hits": integer("How many hits that takes", 1, 100, 1),
        "drop": enum("What it leaves as it breaks", things.DROPS, "nothing"),
        "motion": enum("How it moves (path: along its path)", things.MOTIONS, "still"),
        "speed": integer("How fast it moves (along a path, tenths of a unit a frame)", default=0),
        **PATH,
        "radius": integer("How far it moves: a circle's radius, a bob's height, how far it slides or lifts, a rock's "
                          "degrees", default=0),
        "start": number("Where in its motion it starts (0 to 1)", 0, 1, 0),
        "touch": enum("What touching it does", things.TOUCHES, "none"),
        "amount": integer("A heal's or hurt's health (16 a heart), or rupees", default=0),
        "flag": flag_ref("The flag a \"flag\" touch (or \"once\") sets"),
        "once": boolean("Taken away for good once touched (its flag set)"),
        "need": flag_ref("Shown only while this flag is set"),
        "moves_on": flag_ref("As this flag is set it goes the way \"moves\" says (and back as it's cleared): a gate, a "
                             "bridge"),
        "moves": enum("What it does as its \"moves_on\" flag is set: goes up, down, aside (to its left), ahead, away "
                      "(it isn't there), or its motion starts", things.MOVES, "up"),
        "moves_by": number("How far it goes (its own size that way, unless it says)", -things.MOVES_FAR,
                           things.MOVES_FAR)})}), model=MODEL, modelLook=MODEL_LOOK)}

PUZZLES = {"description": "The puzzles part (makerkit/parts/puzzles.py)", "$defs": kinds("puzzles.schema.json", {
    "event": put_kind("An event: unseen, it waits on what it asks, then does it", {
        "when": obj("What it waits for (all of it together)", {
            "flags": array("Up to 4 flags: all set (or any one)", flag_ref("A flag"), 0, 4),
            "any": boolean("Any one of its flags, not all"),
            "cleared": {"description": "A room's enemies all beaten: true (its own room) or a room's name",
                        "type": ["boolean", "string", "integer"]},
            "beaten": {"description": "No foe left of a part of the room, a box: none in it, and none that was put "
                                      "there gone after Link", "type": "array", "items": {"type": "number"},
                       "minItems": 4, "maxItems": 6},
            "inside": {"description": "Link inside a box: [x0, z0, x1, z1] (from the floor up) or [x0, y0, z0, x1, "
                                      "y1, z1]", "type": "array", "items": {"type": "number"}, "minItems": 4,
                       "maxItems": 6},
            "after": number("Held this many seconds in a row first", 0, default=0)}),
        "then": obj("What it does to a flag", {"set": flag_ref("The flag it sets"),
                                               "clear": flag_ref("The flag it clears")}),
        "chime": boolean("The solved chime as it happens", True),
        "look": one_of("A short look at a spot as it happens", POS, obj("A look", {
            "at": POS, "seconds": number("How long it lasts", default=puzzles.LOOK_SECONDS)}, ["at"])),
        "cutscene": string("A cutscene of the project's played as it happens, by its name (never with a look)"),
        "every": boolean("Every time its condition comes to hold again (else once)")}),
    "switch": put_kind("A switch (Obj_Switch)", {
        "type": enum("On the floor, stepped on; a crystal, set by anything that strikes it; or an eye, by an arrow",
                     puzzles.SWITCH_TYPES, "floor"),
        "flag": switch("Its switch flag"),
        "mode": enum("Once, toggled or held down (a floor switch's alone)", puzzles.SWITCH_MODES, "once"),
        "big": boolean("The big floor switch, for a Goron's pound")}, ["flag"]),
    "chest": put_kind("A chest (En_Box; one of the project's items: the runtime's chest of it, En_Maker_Item's)", {
        "item": ref(C + "item", "What it holds: one of the game's by its get-item name (GI_RUPEE_RED, "
                                "GI_KEY_SMALL...), or one of the project's \"items\" by its id or name"),
        "flag": one_of("Its chest flag (0 to 31)", integer("0 to 31", 0, 0x1F), single("A chest flag", "chest", 0,
                                                                                       0x1F)),
        "size": enum("Its size (ornate: the boss key's chest)", ("small", "big", "ornate"), "small"),
        "appear": one_of("It appears on a switch flag, or as the room's cleared", ref(C + "switchFlag"),
                         enum("The room's clear", ["cleared"])),
        "falls": boolean("It falls in from its pos as it appears")}, ["item", "flag"]),
    "pot": put_kind("A pot (Obj_Tsubo)", {
        "drop": enum("What it drops", puzzles.DROPS, "nothing"),
        "flag": integer("Its collectible flag (1 to 127; none: there again each visit)", 1, 0x7F)}),
    "crate": put_kind("A crate (Obj_Kibako; big: Obj_Kibako2, only to a bomb, a powder keg or a Goron's punch)", {
        "big": boolean("The big one"), "drop": enum("What it drops", puzzles.DROPS, "nothing"),
        "flag": integer("Its collectible flag (1 to 127)", 1, 0x7F)}),
    "torch": put_kind("A torch (Obj_Syokudai)", {
        "lit": enum("Lit, unlit, lit by its switch flag, or setting it once lit", puzzles.TORCH_LIT, "lit"),
        "flag": switch("Its switch flag (by_switch and sets_switch)")}),
    "block": put_kind("A push block (Obj_Oshihiki)", {
        "size": enum("small (any form), medium or large (a Zora's or a Goron's strength)", puzzles.BLOCK_SIZES,
                     "medium"),
        "gone_on": switch("Gone once this switch flag is set"),
        "appears_on": switch("There only once this switch flag is set")}),
    "enemy": put_kind("An enemy of the games' by name (\"oot_\"...: Ocarina of Time's, by that game's own code)", {
        "enemy": enum("Which", puzzles.ENEMIES),
        "variant": enum("Its kind (its first by default)",
                        sorted({v for _, _, vs in puzzles.ENEMIES.values() for v in vs})),
        "path": array("Where one that goes along a path goes, round and round, point after point (Ocarina of Time's White "
                      "Bubble and big Green one): each a cell of its room, [column, row], or a spot, [x, y, z]",
                      array("A cell or a spot", number("A number"), 2, 3), 1, rooms.PATH_POINTS)}, ["enemy"]),
    "pickup": put_kind("A pickup on the floor (En_Item00)", {
        "item": enum("What it is", puzzles.PICKUPS, "rupee_green"),
        "flag": one_of("Its collectible flag (1 to 127)", integer("1 to 127", 1, 0x7F),
                       single("A collectible flag", "collectible", 1, 0x7F))}),
})}



def of_any(key):
    """Every value a prop of the game's may have of a choice (each its own: "props")"""
    return sorted({v for e in PROPS_TABLE.values() for v in e.get(key, [])})


PROPS_TABLE = props.table()
PROPS = {
    "description": "The props part (makerkit/parts/props.py): the game's own things by name. \"props\" says what each has: "
                   "its choices (the first is what it is unless it says), whether it needs a path or a switch flag, and "
                   "what it needs round it",
    "props": PROPS_TABLE,
    "$defs": kinds("props.schema.json", {
        "prop": put_kind("One of the game's own things, by name (its fields: \"props\" above)", dict(PATH, **{
            "prop": enum("Which", PROPS_TABLE),
            "variant": enum("Which of its kinds", of_any("variant")),
            "size": enum("Its size", of_any("size")),
            "speed": enum("How fast it goes", of_any("speed"), "normal"),
            "colour": enum("Its colour", of_any("colour")),
            "wait": number("How long it rests at each end of its path, in seconds", 0, 3.5, 1),
            "breaks": boolean("It breaks at its path's end and comes again from its place (a boulder)"),
            "cells": integer("How many squares of 60 it's pushed, the way it's turned", 0, 15, 1),
            "chain": integer("How many links a mine hangs or floats on", 0, 40),
            "drop": enum("What's in it", puzzles.DROPS, "nothing"),
            "flag": integer("Its collectible flag, that keeps what was in it taken (1 to 127)", 1, 0x7F),
            "sets": switch("The switch flag it sets for good as it's broken, melted, burned, struck or pushed home"),
            "appears_on": switch("There only once this switch flag is set"),
            "gone_on": switch("Out while this switch flag is set"),
            "moves_on": switch("It goes only once this switch flag is set"),
            "stops_on": switch("It stops while this switch flag is set")}), ["prop"])})}

NEXT = {"description": "Another node, by its name or its place in the talk (\"end\" or none: the talk ends)",
        "type": ["string", "integer", "null"]}
HEAL = {"description": "Health given: 16 a heart, or \"full\"",
        "anyOf": [integer("1 to 320", 1, people.FULL_HEAL), enum("All of it", ["full"])]}
ACTION = one_of("An action, done as the talk passes it",
                obj("Rupees given", {"rupees": integer("How many", 1)}, ["rupees"]),
                obj("Health given", {"heal": HEAL}, ["heal"]),
                obj("A flag set", {"set": flag_ref("The flag")}, ["set"]),
                obj("A flag cleared", {"clear": flag_ref("The flag")}, ["clear"]),
                obj("An item given", {"give": ref(C + "item", "The item")}, ["give"]))
NODE = obj("A node of a talk: one of say, ask, if, give, pay, rupees, heal, set, clear and shop", {
    "name": string("Its name (other nodes go to it by name)"),
    "say": message("A box"),
    "ask": message("A question: its message has {two-choice} or {three-choice}"),
    "choices": array("The node each choice goes to", NEXT, 2, 3),
    "if": flag_ref("A flag's branch: \"then\" while it's set, else \"else\""),
    "then": NEXT, "else": NEXT, "next": NEXT,
    "give": ref(C + "item", "An item given, held up"),
    "pay": integer("Rupees taken (\"else\": too few)", 1),
    "rupees": integer("Rupees given", 1),
    "heal": HEAL,
    "set": flag_ref("A flag set"), "clear": flag_ref("A flag cleared"),
    "shop": boolean("Its shop's welcome (a person with a shop)", True),
    "do": array("Actions done before its box (a say's or an ask's)", ACTION)})
HOURS = obj("A stretch of the clock when (and where) it's here", {
    "from": ref(C + "time", "From"), "to": ref(C + "time", "Up to (across midnight when earlier; the same: all day)"),
    "days": array("Which of the three days (all by default)", integer("1 to 3", 1, 3), 1, 3),
    "at": POS, "walk": array("Two to four points walked from \"from\" to \"to\"", POS, 2),
    "when": flag_ref("Only while this flag is set")})
SHOP = obj("What it sells across its counter", dict(
    {"items": array("Its items", obj("An item on sale", {
        "item": ref(C + "item", "What it sells"), "price": integer("Its price in rupees", 0),
        "text": message("Its box: a {three-choice} message (buy, something else, no thanks)"),
        "once": flag_ref("Sold once: set as it's sold")}, ["item", "price", "text"]), 1)},
    **{key: message(f"The counter's {key.replace('_', ' ')} box (the part's own plain words by default)")
       for key, _ in people.SHOP_TEXTS}), ["items"])
TALK_OR_NAME = {"description": "What it says: its own nodes, or one of the project's \"talks\" by name",
                "anyOf": [ref("#/$defs/talk"), {"type": "string"}]}
PEOPLE = {"description": "The people part (makerkit/parts/people.py)", "$defs": dict(kinds("people.schema.json", {
    "person": put_kind("A person of the game's look", {
        "look": enum("Its look", people.LOOKS, "man"),
        "model": ref("things.schema.json#/$defs/model", "Or any of the game's models as its look"),
        "model_look": ref("things.schema.json#/$defs/modelLook"),
        "turns": boolean("It turns to Link (a model's look)", True), "scale": number("Its size", 0.1, 10, 1.0),
        "range": integer("How near Link talks to it (0: the usual)", 0, 1000, 0),
        "act": ref("cutscenes.schema.json#/$defs/move", "A move it does over and over as it stands (a palette's look)"),
        "talk": TALK_OR_NAME, "hours": array("When (and where) it's here: none, always", HOURS), "shop": SHOP}),
    "sign": put_kind("A signpost, read with A", {"text": message("Its message (best a \"sign\" box)"),
                                                  "talk": TALK_OR_NAME}),
}), node=NODE, talk=array("A talk: its nodes, the first its start", ref("#/$defs/node"), 1),
    talks={"type": "object", "description": "Talks the project shares, by name",
           "additionalProperties": ref("#/$defs/talk")})}

MODEL_REF, LOOK_REF = "things.schema.json#/$defs/model", "things.schema.json#/$defs/modelLook"
BODY = {"description": "A body: a ready-made one's name, or one of its own (makerkit/parts/fight.py)", "anyOf": [
    enum("A ready-made one", [fight.FLAME, *fight.FIGHTERS]),
    obj("A body of its own: any model, with an animation for each thing it does", {
        "like": enum("The ready-made one it starts from", fight.FIGHTERS),
        "model": ref(MODEL_REF, "Its model"), "model_look": ref(LOOK_REF),
        "poses": obj("An animation of its model's, by name, for each thing it does",
                     {k: string(f"Its {k.replace('_', ' ')} (its standing one by default)") for k in fight.POSES}),
        "size": number("Its size, over the model's own", 0.05, 20, 1.0),
        "radius": integer("How wide it is to a blow", *fight.RADIUS[1:]),
        "height": integer("How tall it is to a blow", *fight.HEIGHT[1:]),
        "lift": integer("How high it floats", *fight.LIFT[1:], 0),
        "dips": boolean("It comes down to the floor in its openings"), "bobs": boolean("Up and down a little"),
        "parts": array("Models beside it, such as hands: [model, [side, up, ahead], attack animation, its other]", {
            "type": "array", "minItems": 2, "maxItems": 4,
            "prefixItems": [ref(MODEL_REF, "The model"), numbers("Where, by its body", 3),
                            {"description": "Its attack animation", "type": ["string", "null"]},
                            {"description": "Its other attack animation", "type": ["string", "null"]}]},
            0, fight.PARTS_MAX),
        "tail": {"description": "Models that follow it, one behind the other: [model, how many, how far apart]",
                 "type": "array", "minItems": 3, "maxItems": 3,
                 "prefixItems": [ref(MODEL_REF, "The model"), integer("How many", 1, fight.TAIL_MAX),
                                 number("How far apart", 5, 400)]},
        "voice": {"description": "Its sounds (none said: its ready-made one's)",
                  "anyOf": [enum("A voice", fight.VOICES), {"type": "null"}]}})]}
TOUGH = obj("What hurts it (its body's by default)", {
    "armour": enum("When it can be hurt", fight.ARMOURS, "none"),
    "stuns": array("The weapons that knock it down", enum("", fight.WEAPONS)),
    "hurts": array("The only weapons that hurt it (none: all)", enum("", fight.WEAPONS))})
CARD = obj("A card: an attack of a boss's or a creature's", dict(
    {"kind": enum("What it does", fight.KINDS),
     "weight": integer("How often it comes up in a phase dealt at random", 1, boss.DECK_MAX, 1),
     "finish": enum("A grab's end", fight.FINISHES, "throw"),
     "spread": enum("How a volley's shots go: one after another, side by side, or all round it", fight.SPREADS, "stream"),
     "element": enum("What it's made of: its colours, and what it does to him", fight.ELEMENTS, "plain"),
     "near": integer("Only while Link is this far off or further", 0, fight.NEAR, 0),
     "far": integer("Only while Link is this near or nearer (0: any distance)", 0, fight.NEAR, 0),
     "windup_anim": string("An animation of its body's for this wind-up alone"),
     "attack_anim": string("An animation of its body's for this attack alone"),
     "creature": ref("#/$defs/creatureValue", "A summon's creature of the maker's"),
     "actor": ref(C + "actor", "A summon's enemy of the game's"), "params": integer("A summon's params", default=0),
     "object": ref(C + "object", "A summon's object (its profile's by default)")},
    **{key: number(f"Its {key} (each kind's least and most: makerkit/parts/fight.py's LIMITS)")
       for key in sorted({k for limits in fight.LIMITS.values() for k in limits})}), ["kind"])
CARD_LISTED = {"anyOf": [{"type": "string"}, ref("#/$defs/card"), obj("A named card and its weight here", {
    "card": string("The card's name"), "weight": integer("Its weight here", 1, boss.DECK_MAX)}, ["card"])]}
CREATURE = {
    "creature": {"description": "The creature it starts from: a ready-made one, or one of the project's \"creatures\"",
                 "type": "string"},
    "look": ref("#/$defs/body", "Its body"), "scale": number("Its size", *creatures.SCALE[1:], 1.0),
    "tough": ref("#/$defs/tough"),
    "health": integer("How much it takes: a sword's slash is 1", *creatures.HEALTH[1:], creatures.HEALTH[0]),
    "idle": enum("What it does until it sees Link", creatures.IDLES, "stand"),
    "roam": integer("How far it wanders", *creatures.ROAM[1:], creatures.ROAM[0]),
    "notice": integer("How far off it sees Link", *creatures.NOTICE[1:], creatures.NOTICE[0]),
    "move": enum("How it goes once it has", fight.MOVES, "chase"),
    "speed": number("How fast, units a frame", *creatures.SPEED[1:], creatures.SPEED[0]),
    "cards": array("Its attacks", CARD_LISTED, 0, creatures.CARDS_MAX),
    "pause": integer("Frames between its attacks", *creatures.PAUSE[1:], creatures.PAUSE[0]),
    "touch": integer("The damage of bumping into it (16 a heart)", *creatures.TOUCH[1:], creatures.TOUCH[0]),
    "drop": enum("What it leaves", creatures.DROPS, "a_bit_of_everything"),
    "hops": boolean("It goes in hops"), "steady": boolean("A blow doesn't stop what it's doing"),
    "bursts": boolean("It goes up in an explosion"), "lens": boolean("Seen only with the Lens of Truth"),
    "catches": boolean("A guard: it doesn't fight Link, it sees him and he's back where he came into the scene"),
    **PATH}
PHASE = obj("A phase of the fight", {
    "from": number("The share of its health it starts at (the first 1.0)", 0, 1),
    "order": enum("Dealt in turn or at random", boss.ORDERS, "turn"),
    "cards": array("Its cards: a name of the project's \"cards\", one written in place, or {card, weight}", CARD_LISTED,
                   1, boss.PHASE_CARDS),
    "pause": integer("Frames between cards", 10, 200, 40),
    "speed": number("How fast it goes between cards", 0.5, 8, 2.5),
    "move": enum("How it goes between cards", fight.MOVES, "chase")}, ["cards"])
BOSS = {"description": "The boss part (makerkit/parts/boss.py)", "$defs": dict(kinds("boss.schema.json", {
    "boss": put_kind("A boss fought in its room: one of the project's own, its attacks a deck of cards, or one of the "
                     "game's (\"fight\")", {
        "fight": enum("A boss of the game's own, fought as in the game: its logic, cutscenes, title, music and health "
                      "are the game's, and it has its room to itself", fights.FIGHTS),
        "stands": array("Where a Wizrobe of the game's comes up, each a cell of the room, [column, row], or a spot, "
                        "[x, y, z] (four round him by default)", array("A cell or a spot", number("A number"), 2, 3),
                        boss.STANDS_MIN, boss.STANDS_MAX),
        "variant": enum("Which of its kinds a fight of the game's is, for one that has some (its first by default)",
                        [v for f in fights.FIGHTS.values() for v in f.get("variants", ())]),
        "lost": entrance("Where a pirate leader of the game's sends Link when she beats him (the scene's first spawn "
                         "by default)"),
        "look": ref("#/$defs/body", "Its body (the kit's flame by default)"), "tough": ref("#/$defs/tough"),
        "scale": number("Its size", 0.25, 4, 1.0),
        "health": integer("The blows it takes", 1, 200, 8), "title": message("Its title card"),
        "music": ref(C + "song", "Its theme (NA_BGM_MINI_BOSS by default)"),
        "phases": array("Its phases, each from a share of its health on", PHASE, 1, boss.PHASES_MAX),
        "refuse": array("What Link can't use in its fight", enum("", boss.REFUSE)),
        "reward": obj("What beating it gives", {
            "flag": flag_ref("Set when it's beaten"), "heart": flag_ref("A heart container until this is set"),
            "warp": {"description": "A blue warp out: true or \"back\", or where it leads",
                     "anyOf": [{"type": "boolean"}, entrance("Where it leads")]}}, ["flag"])},
        ["reward"]),
    "creature": put_kind("An enemy of the maker's: any model, with a deck of attacks", dict(
        CREATURE, flag=flag_ref("Set as it's beaten, and it's gone from then on"))),
}), body=BODY, tough=TOUGH, card=CARD, creatureValue={
    "description": "A creature: a name, or its own", "anyOf": [{"type": "string"}, ref("#/$defs/creatureOwn")]},
    creatureOwn=obj("A creature of the project's own: what it starts from, and what's its own", CREATURE),
    cards={"type": "object", "description": "Cards the project names, by name",
           "additionalProperties": ref("#/$defs/card")},
    creatures={"type": "object", "description": "Creatures the project names, by name",
               "additionalProperties": ref("#/$defs/creatureOwn")})}

ITEM = obj("An item of the project's own: one of the runtime's item slots", {
    "id": string("What the project calls it (its name by default)"),
    "name": string("What the pause menu shows (' ' to '~', at most 128 pixels wide)", min_length=1),
    "about": {"description": "Its box as it's held up: a message's name, or the text itself",
              "anyOf": [{"type": "string"}, ref("project.schema.json#/$defs/message")]},
    "icon": {"description": "One of the game's item icons by name (ITEM_ROOM_KEY), or a 32x32 picture of its own",
             "anyOf": [string("An ITEM_ name, or one of Ocarina of Time's (oot:boomerang)"),
                       obj("Its pixels", {"rgba": {"description": "8192 hex digits, 1024 [r, g, b, a] pixels or 4096 "
                                                                  "numbers", "type": ["string", "array"]}}, ["rgba"]),
                       obj("Rows of characters and their colours", {
                           "rows": array("32 rows of 32 characters (\".\" and \" \" clear)", {"type": "string"}, 32,
                                         32),
                           "palette": {"type": "object", "description": "Each character's colour",
                                       "patternProperties": {"^.$": ref(C + "color")},
                                       "additionalProperties": False}}, ["rows"])]},
    "use": enum("What its C button does", items_part.USES, "none"),
    "amount": integer("A heal's, magic's or rupees' amount", default=0),
    "consumed": boolean("Taken back once used"),
    "flag": flag_ref("The flag a flag item sets"),
    "fight": enum("Its rule in a boss fight", items_part.FIGHTS, "allowed"),
    "power": enum("A mask's power", items_part.POWERS),
    "damage": integer("A blow's damage", 1, 16, 1), "speed": integer("A shot's speed", default=items_part.SPEED),
    "reach": integer("How far a shot flies (a swing: from Link; a smash: how wide)", default=items_part.REACH),
    "color": ref(C + "color", "A shot's streak's colour"),
    "element": enum("What its blows are made of", items_part.ELEMENTS, "none"),
    "model": ref("things.schema.json#/$defs/model", "Any of the games' models as what flies, or a smash's hammer"),
    "model_look": ref("things.schema.json#/$defs/modelLook"),
    "model_size": number("How big it is, over its usual size", *items_part.MODEL_SIZE[1:], items_part.MODEL_SIZE[0]),
    "cost": integer("The magic each use takes", 0, items_part.COST_MOST, 0),
    "seconds": integer("How long a guard lasts", 1, items_part.SECONDS_MOST, items_part.SECONDS)}, ["name"])
ITEMS = {"description": "The items part (makerkit/parts/items.py)", "$defs": dict(kinds("items.schema.json", {
    "item": put_kind("One of the project's items lying there for Link", {
        "item": string("The item's id or name"),
        "once": flag_ref("A once pickup: set as it's taken, never there again while it's set")}, ["item"]),
}), projectItem=ITEM)}

LINK = {"description": "The link part (makerkit/parts/link.py)", "$defs": {
    "link": obj("What Link begins with, where the project's game begins in the project or in Clock Town, and in a test", {
        "hearts": integer("His hearts", *link.HEARTS[1:], link.HEARTS[0]),
        "magic": integer("His magic: none, a meter, or one twice as long", 0, 2, 0),
        "defense": boolean("Each blow half as hard"),
        "rupees": integer("His rupees, as many as his wallet holds", 0, link.WALLETS[-1], 0),
        "wallet": enum("How many rupees his wallet holds", link.WALLETS, link.WALLETS[0]),
        "sword": enum("His sword", [r[0] for r in link.SWORDS], link.SWORDS[0][0]),
        "shield": enum("His shield", [r[0] for r in link.SHIELDS], link.SHIELDS[0][0]),
        "has": array("What's in his menu: the game's things by name (" + ", ".join(link.THING) + "), and the project's "
                     "own items by id or name", {"type": "string"}),
        "arrows": enum("How many arrows his quiver holds, full", link.QUIVERS, link.QUIVERS[0]),
        "bombs": enum("How many bombs his bag holds, full", link.BAGS, link.BAGS[0]),
        "bottles": array("His bottles, each with what's in it", enum("", [r[0] for r in link.BOTTLES]), 0,
                         link.BOTTLES_MAX),
        "songs": array("The songs he knows (the ocarina comes with them)", enum("", [r[0] for r in link.SONGS])),
        "buttons": array("What's on C-left, C-down and C-right: names of what he has, or null for nothing (its first "
                         "three by default)", {"type": ["string", "null"]}, 0, link.BUTTONS)})}}

PLACES = {"description": "The places part (makerkit/parts/places.py): changes to the game's own rooms", "$defs": {
    "place": obj("A change to a room of the game's", {
        "what": enum("What it does", places.WHAT),
        "scene": string("The game's scene, by its SCENE_ name", "^SCENE_[A-Z0-9_]+$"),
        "room": integer("Its room (-1: every room)", -1, 31),
        "pos": POS, "yaw": YAW,
        "to": entrance("Where a door, an exit or a grotto leads"),
        "way_back": boolean("A door's way back out to it", True),
        "put": ref("put.schema.json", "What an add puts in"),
        "all_rooms": boolean("An add in every room of the scene"),
        "actor": ref(C + "actor", "The actor a skip leaves out"),
        "exit": integer("The scene's exit an exit sends elsewhere", 0),
        "when": obj("When it's there", {
            "half_days": array("The half-days", enum("A half-day", places.HALF_DAYS_BITS)),
            "need": flag_ref("Only while set"), "unless": flag_ref("Only while not set"),
            "variants": boolean("In the scene's variants too"), "any_layer": boolean("In any of its layers"),
            "item": string("Only while Link has this item of the project's"),
            "not_item": string("Only while this item of the project's is there for him to get")})},
        ["what", "scene"])}}

WHO = string("Who: \"link\", or a person's name (a person put in a room of the cutscene's scene)")


def clip(desc, props, required=()):
    """A clip of a track: from "at" seconds into the film for "seconds" (its kind's default by its shot or do)"""
    return obj(desc, dict({"at": number("When it begins: seconds into the film", 0, 300, 0),
                           "seconds": number("How long it lasts, in seconds", 0, 300),
                           "name": string("Its name: the app's (makerkit doesn't read it)")}, **props), required)


def track(kind, desc, clip_def, extra=None):
    props = {"kind": {"const": kind, "description": "What the track is"},
             "name": string("Its name: the app's (makerkit doesn't read it)"),
             "muted": boolean("Left out of the film (the editor's mute)"),
             "clips": array("Its clips", ref(f"#/$defs/{clip_def}"))}
    props.update(extra or {})
    return obj(desc, props, ["kind"])


BENDS = obj("Each joint's bend: three angles in degrees, -180 to 180 (makerkit/parts/cutscenes.py says what each means "
            "for each joint)", {j: array(f"The {j.replace('_', ' ')}'s bend", number("An angle", -180, 180), 3, 3)
                                for j in cutscenes.JOINTS})
POSE_KEY = obj("A pose key: the pose at a moment of the clip", {
    "at": number("When: seconds into the clip", 0, 300, 0),
    "ease": enum("How it's eased into from the key before (step: held, then at once)", cutscenes.KEY_EASES,
                 "smooth"),
    "bends": BENDS,
    "move": array("How far it has them from where they stood as the clip began: to their left, up, forward",
                  number("Units", -cutscenes.MOVE_MAX, cutscenes.MOVE_MAX), 3, 3),
    "spin": number("How far round to their left it has spun them, in degrees (720: twice)",
                   -cutscenes.SPIN_MAX, cutscenes.SPIN_MAX, 0),
    "flip": number("How far head over heels, forward, it has turned them, in degrees", -cutscenes.SPIN_MAX,
                   cutscenes.SPIN_MAX, 0)})
CUTSCENES = {"description": "The cutscenes part (makerkit/parts/cutscenes.py)", "$defs": {
    "move": obj("A move done over and over: a pose clip's keys, eased from one to the next and round again", {
        "name": string("Its name, shown in the editor (the ready move it is)"),
        "seconds": number("How long once round takes", 0.05, 60, 2),
        "keys": array("Its keys, in order, the first at 0", POSE_KEY, 1, people.ACT_KEYS_MAX),
        "exact": boolean("Its stances whole: arms and legs from hanging straight, not from how it stands")}, ["keys"]),
    "cutscene": obj("A cutscene: a film on a timeline of tracks, played in a room of one of the project's scenes", {
        "name": string("Its name (an event names it)"),
        "scene": string("The scene it happens in: its spots are that scene's"),
        "room": NAMED,
        "plays": one_of("What plays it: an event that names it, Link coming into its room, or coming in through a "
                        "door", enum("An event, or coming into its room", cutscenes.PLAYS, "event"),
                        obj("Coming in through a door", {"door": integer("The door, by its place in the scene's "
                                                                         "doors (from 0)", 0)}, ["door"])),
        "once": boolean("Only the first time ever", True),
        "skip": boolean("Start skips it", True),
        "seconds": number("Its length in seconds (none: the end of its last clip)", 0.5, 300),
        "tracks": array("Its tracks, each a row of the timeline", {"anyOf": [
            ref("#/$defs/cameraTrack"), ref("#/$defs/wordsTrack"), ref("#/$defs/actorTrack"),
            ref("#/$defs/puppetTrack"), ref("#/$defs/screenTrack"), ref("#/$defs/soundTrack")]})}, ["scene", "room"]),
    "cameraTrack": track("camera", "The camera: its shots", "shot"),
    "wordsTrack": track("words", "Words in boxes", "words"),
    "actorTrack": track("actor", "Link or a person: what they do", "act", {"who": WHO}),
    "puppetTrack": track("puppet", "Stop motion: Link and the people posed as dolls, picture by picture", "puppet"),
    "screenTrack": track("screen", "The screen: fades, flashes, shakes", "screen"),
    "soundTrack": track("sound", "Music and sounds", "sound"),
    "shot": clip("A shot of the camera's, held until the next one", {
        "shot": enum("The shot", cutscenes.SHOTS, "still"),
        "eye": ref(C + "pos", "Where the camera is (still, move)"),
        "look": ref(C + "pos", "What it looks at (still, move; what an orbit goes round)"),
        "to_eye": ref(C + "pos", "Where a move takes the camera"),
        "to_look": ref(C + "pos", "What it looks at by a move's end"),
        "ease": enum("How a move speeds up and slows down", cutscenes.EASES, "smooth"),
        "distance": number("How far from what it frames (orbit, follow, face)", 20, 4000),
        "height": number("How high over it", -2000, 2000),
        "from": number("An orbit's side to begin from, in degrees (0: from +z)", -3600, 3600, 0),
        "turn": number("How far an orbit turns, in degrees", -3600, 3600, 90),
        "who": WHO, "with": WHO,
        "side": number("A follow's way to the left of who it follows", -1000, 1000, 0),
        "look_up": number("How far over who it follows it looks", -500, 500, 40),
        "glide": boolean("Eased into from the last shot (else a cut)"),
        "zoom": number("The view's width in degrees (none: the usual 60)", cutscenes.ZOOM_MIN, cutscenes.ZOOM_MAX)}),
    "words": clip("A box of words", {
        "text": message("What it says: a message of the project's"),
        "who": {"description": "Who says it (placed by them): \"link\", a person's name, or none",
                "type": ["string", "null"]},
        "wait": boolean("The film waits for the player to close it (else it closes by itself at the clip's end)",
                        True)}, ["text"]),
    "act": clip("What who does", {
        "do": enum("What they do", cutscenes.DOES),
        "to": ref(C + "pos", "Where they walk to, or are put"),
        "run": boolean("They run"),
        "yaw": number("The way they turn to, in degrees (0 faces +z, 90 +x)", -3600, 3600, 0),
        "toward": one_of("Who or what they face", WHO, ref(C + "pos")),
        "act": string("An act's animation, by its name in the animation library (Link's, or the person's look's: "
                      "the editor lists them)"),
        "loop": boolean("An act goes on (else once, held at its end; by default its animation's own)"),
        "speed": number("An act's speed (1 the game's, 0 holds its first frame: a pose of it)", 0,
                        cutscenes.SPEED_MAX, 1),
        "first_frame": integer("The act's frame it begins on", 0, default=0),
        "last_frame": integer("The act's frame it ends on (none: its last)", 0),
        "blend": integer("Frames an act blends in over, from what they did", 0, cutscenes.BLEND_MAX, 5),
        "keys": array("A pose's keys (the rig), in order", POSE_KEY),
        "exact": boolean("A pose is the whole stance: arms and legs from hanging straight, not from what they play"),
        "hold": boolean("A pose stays on after its clip, to the film's end"),
        "name": string("A pose's name, shown on its clip (the editor's: the ready move it began from)")}, ["do"]),
    "puppet": clip("A stop motion film: it lasts its pictures", {
        "each": integer("Frames each picture is held (20 a second: 2 is 10 pictures a second, 5 is 4)", 1,
                        cutscenes.EACH_MAX, 3),
        "pictures": array("Its pictures, in order", obj("A picture: every doll's place and pose at once", {
            "hold": integer("It's shown this many times as long", 1, cutscenes.PICTURE_HOLDS, 1),
            "dolls": {"type": "object", "description": "Its dolls, by who they are (\"link\", or a person's name); one "
                      "left out stays as it was",
                      "additionalProperties": obj("A doll", {
                          "pos": ref(C + "pos", "Where its feet are"),
                          "yaw": number("The way it faces, in degrees (0 faces +z, 90 +x)", -3600, 3600, 0),
                          "lift": number("Its body lifted over its feet's place (below 0: down)", -cutscenes.LIFT_MAX,
                                         cutscenes.LIFT_MAX, 0),
                          "bends": BENDS}, ["pos"])}}, ["dolls"]))}, ["pictures"]),
    "screen": clip("What the screen does", {
        "do": enum("What it does", cutscenes.SCREENS),
        "color": ref(C + "color", "A fade's or a flash's colour"),
        "strength": integer("A shake's or a quake's strength", 1, cutscenes.STRENGTH_MAX)}, ["do"]),
    "sound": clip("Music or a sound", {
        "do": enum("What plays", cutscenes.SOUND_DOES),
        "song": ref(C + "song", "A song (music)"),
        "sound": enum("A sound of the game's (sound)", cutscenes.SOUNDS)}, ["do"]),
}}

PUT_KINDS["actor"] = "project.schema.json"
PROJECT = obj("A Zelda maker project (maker/README.md, \"The project file\")", {
    "format": string(f"The format it's written in ({formats.FORMAT})", "^maker-[0-9]+$"),
    "name": string("Its name"), "about": string("What it is, in a line or two"),
    "playtest": string("Its play test route (maker/test.sh)"),
    "text": {"type": "object", "description": "Its messages, by name", "additionalProperties": ref("#/$defs/message")},
    "flags": array("Its own flags: kept through the Song of Time, or for the cycle", {"anyOf": [
        string("A kept flag's name"),
        obj("A flag", {"name": string("Its name"), "cycle": boolean("For the cycle only")}, ["name"])]}),
    "start": entrance("The project's way in"),
    "begin": enum("How a new file of its game begins: with the game's own opening, at the project's start (what's done in "
                  "it kept as Link goes on), or in Clock Town, past the opening", list(project.BEGINS), "game"),
    "clock": enum("Whether the game's clock goes on in its scenes, or time stands still there", list(project.CLOCKS), "runs"),
    "link": ref("link.schema.json#/$defs/link"),
    "scenes": array("Its scenes", ref("#/$defs/scene")),
    "places": array("Changes to the game's own rooms", ref("places.schema.json#/$defs/place")),
    "talks": ref("people.schema.json#/$defs/talks"),
    "cards": ref("boss.schema.json#/$defs/cards"),
    "creatures": ref("boss.schema.json#/$defs/creatures"),
    "items": array("Its own items", ref("items.schema.json#/$defs/projectItem")),
    "cutscenes": array("Its cutscenes", ref("cutscenes.schema.json#/$defs/cutscene"))}, ["format"])
PROJECT["$defs"] = {
    "message": one_of("A message: its text, or its text and its box", string("Its text"), obj("A message", {
        "text": string("Its text: \\n a new line, {break} a new box, marks in braces (makerkit/text.py)"),
        "box": enum("Its box", text.BOXES, "plain"),
        "next": message("Another message shown after it")})),
    "actor": put_kind("A game actor by name", {
        "actor": ref(C + "actor", "The actor (ACTOR_X)"), "params": integer("Its params", default=0),
        "object": ref(C + "object", "Its object (its profile's by default)")}, ["actor"]),
    "scene": obj("A scene of the project's: its rooms (boxes, or drawn on a grid), joined by ways", {
        "name": string("Its name"), "title": message("Its title card's message"),
        "about": string("What it is, in a line"),
        "kind": enum("Its kind: its rooms' types, its keep, cameras and sound", rooms.KINDS, "dungeon"),
        "music": ref(C + "song", "Its music"),
        "outdoor": boolean("Under the game's sky: its rooms open above unless they say otherwise, its light through "
                           "the day"),
        "rooms": array("Its rooms", ref("room.schema.json#/$defs/room"), 1, rooms.ROOMS_MAX),
        "doors": array("The ways between its rooms", ref("room.schema.json#/$defs/way"), 0, rooms.DOORS_MAX),
        "spawns": array(f"Where Link comes in (its entrances 0 to {rooms.SPAWNS_MAX - 1}: one past its spawns is "
                        "spawn 0)", ref("room.schema.json#/$defs/spawn"), 1, rooms.SPAWNS_MAX)}, ["rooms", "spawns"]),
}

PUT = {"description": "Something put in a room: its kind says which part's it is and what else it has",
       "type": "object", "required": ["kind"],
       "anyOf": [{"required": ["pos"]}, {"required": ["cell"]}],
       "properties": {"kind": enum("What it is", sorted(PUT_KINDS))},
       "allOf": [{"if": {"properties": {"kind": {"const": kind}}, "required": ["kind"]},
                  "then": ref(f"{file}#/$defs/{kind}")} for kind, file in sorted(PUT_KINDS.items())]}

FILES = {"project.schema.json": PROJECT, "common.schema.json": COMMON, "room.schema.json": ROOM,
         "put.schema.json": PUT, "things.schema.json": THINGS, "puzzles.schema.json": PUZZLES, "props.schema.json": PROPS,
         "people.schema.json": PEOPLE, "boss.schema.json": BOSS, "items.schema.json": ITEMS, "link.schema.json": LINK,
         "places.schema.json": PLACES, "cutscenes.schema.json": CUTSCENES}
for _name, _doc in FILES.items():
    # (each file's $id its own name: its $refs are relative, found beside it wherever the files are put)
    FILES[_name] = dict({"$schema": DIALECT, "$id": _name}, **_doc)


def documents():
    """{file name: its JSON text}"""
    return {name: json.dumps(doc, indent=1) + "\n" for name, doc in FILES.items()}


# ------------------------------------------------------------------------------------------------------------- validator

TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def resolve(where, file):
    """(the schema a $ref names, its file) from inside `file`"""
    name, _, frag = where.partition("#")
    file = name or file
    node = FILES[file]
    for k in [p for p in frag.split("/") if p]:
        node = node[k.replace("~1", "/").replace("~0", "~")]
    return node, file


def is_type(v, t):
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, TYPES[t])


def validate(v, schema=None, file="project.schema.json", path=(), unknown=None):
    """Every way `v` breaks the schema: [(its path, what)]. With `unknown` a list, the keys no schema has go there (their
    paths) and aren't counted as breaking it"""
    if schema is None:
        schema = FILES[file]
    out = []
    if "$ref" in schema:
        target, tfile = resolve(schema["$ref"], file)
        out += validate(v, target, tfile, path, unknown)
    t = schema.get("type")
    if t is not None and not any(is_type(v, x) for x in (t if isinstance(t, list) else [t])):
        return out + [(path, f"isn't {t}")]
    if "enum" in schema and v not in schema["enum"]:
        out.append((path, f"isn't one of {schema['enum']}"))
    if "const" in schema and v != schema["const"]:
        out.append((path, f"isn't {schema['const']!r}"))
    if isinstance(v, str):
        if "pattern" in schema and not re.search(schema["pattern"], v):
            out.append((path, f"doesn't match {schema['pattern']}"))
        if len(v) < schema.get("minLength", 0):
            out.append((path, "is too short"))
    if is_type(v, "number"):
        if "minimum" in schema and v < schema["minimum"]:
            out.append((path, f"is under {schema['minimum']}"))
        if "maximum" in schema and v > schema["maximum"]:
            out.append((path, f"is over {schema['maximum']}"))
    if isinstance(v, list):
        if len(v) < schema.get("minItems", 0) or len(v) > schema.get("maxItems", len(v)):
            out.append((path, "has the wrong number of items"))
        if isinstance(schema.get("items"), dict):
            for i, x in enumerate(v):
                out += validate(x, schema["items"], file, path + (i,), unknown)
    if isinstance(v, dict):
        out += validate_object(v, schema, file, path, unknown)
    for sub in schema.get("allOf", []):
        out += validate(v, sub, file, path, unknown)
    for key in ("anyOf", "oneOf"):
        if key in schema:
            out += pick(v, schema[key], file, path, unknown, key)
    if "if" in schema:
        branch = "then" if not validate(v, schema["if"], file, path, []) else "else"
        out += validate(v, schema.get(branch, {}), file, path, unknown)
    return out


def validate_object(v, schema, file, path, unknown):
    out = [(path, f"has no {k!r}") for k in schema.get("required", []) if k not in v]
    props = schema.get("properties", {})
    for k, x in v.items():
        if k in props:
            out += validate(x, props[k], file, path + (k,), unknown)
            continue
        pats = [s for p, s in schema.get("patternProperties", {}).items() if re.search(p, k)]
        for s in pats:
            out += validate(x, s, file, path + (k,), unknown)
        extra = schema.get("additionalProperties", True)
        if pats or extra is True:
            continue
        if extra is not False:
            out += validate(x, extra, file, path + (k,), unknown)
        elif unknown is not None:
            unknown.append(path + (k,))
        else:
            out.append((path + (k,), "isn't a key here"))
    return out


def pick(v, alts, file, path, unknown, key):
    """anyOf, oneOf: the first alternative `v` keeps to (its unknown keys aside); none: it breaks them all"""
    matched = []
    for alt in alts:
        found = []
        if not validate(v, alt, file, path, found):
            matched.append(found)
    if not matched:
        return [(path, f"is none of what it can be ({key})")]
    if key == "oneOf" and len(matched) > 1:
        return [(path, "is more than one of what it can be (oneOf)")]
    if unknown is not None:
        unknown += matched[0]
    return []


def warn_unknown(project):
    """A warning for every key of the project's that the format hasn't (a typo, or a key of a newer format's), where it
    is"""
    found = []
    validate(project, unknown=found)
    for path in found:
        with at(path=list(path[:-1])):
            warn(f"{path[-1]!r} isn't a key makerkit knows here (a typo?): it's left out", key=path[-1],
                 code="unknown-key")
