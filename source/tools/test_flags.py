#!/usr/bin/env python3
"""
The flags a room's actors name (scenekit.flag_decoders and flags_used, read by tools/kit.py room --flags and
check_places' note on a line's switch flag), checked without the user's ROM: the decoders come from the decomp's own
headers, so a decomp bump that loses one fails here, and flags_used runs on a scene made up here. Run by
scripts/check.sh.

Usage: test_flags.py <mod dir> <decomp dir>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_places  # noqa: E402
import scenekit  # noqa: E402

MIN_SWITCH = 120  # Switch decoders read from the headers (125 when it was written): fewer means the parser lost some
failures = []


def check(what, ok):
    print(f"  {'ok  ' if ok else 'FAIL'} {what}")
    if not ok:
        failures.append(what)


def decoded(decoders, actor, kind, P, rot=(0, 0, 0)):
    return sorted({f for k, _, fn in decoders.get(actor) or [] if k == kind for f in scenekit._flags_of(fn, P, rot)})


def main():
    mod, decomp = Path(sys.argv[1]), Path(sys.argv[2])
    decoders = scenekit.flag_decoders(decomp)
    print("==> Decoders from the actors' headers")
    check("ACTOR_DOOR_SHUTTER's switch flag is its params & 0x7F",
          all(decoded(decoders, "ACTOR_DOOR_SHUTTER", "switch", P) == [P & 0x7F] for P in (0x0013, 0x1A2B, 0x7F)))
    check("ACTOR_EN_BOX's chest flag is its params & 0x1F",
          all(decoded(decoders, "ACTOR_EN_BOX", "chest", P) == [P & 0x1F] for P in (0x0817, 0x5ABE, 0x001F)))
    check("ACTOR_OBJ_TAKARAYA_WALL's switch flag is its rot z (a rotation, not its params)",
          decoded(decoders, "ACTOR_OBJ_TAKARAYA_WALL", "switch", 0, (0, 0, 0x21)) == [0x21])
    switch = [1 for how in decoders.values() if how for kind, _, _ in how if kind == "switch"]
    check(f"at least {MIN_SWITCH} switch decoders ({len(switch)})", len(switch) >= MIN_SWITCH)
    lost = sorted(scenekit.switch_callers(decomp) - set(decoders))
    check("every actor that calls Flags_*Switch is decoded, or in FLAG_PARAMS_BY_HAND"
          + (f" (not: {', '.join(lost)})" if lost else ""), not lost)

    print("==> flags_used on a made-up scene")
    names = ["ACTOR_PLAYER", "ACTOR_DOOR_SHUTTER", "ACTOR_EN_BOX", "ACTOR_OBJ_MOD_SOLID", "ACTOR_EN_ITEM00",
             "ACTOR_OBJ_TAKARAYA_WALL"]

    def actor(name, params, rot=(0, 0, 0)):
        return {"id": names.index(name), "params": params, "spawn_rot": rot}

    scene = {"layers": {0: {"transitions": [{"index": 0, "id": names.index("ACTOR_DOOR_SHUTTER"), "params": 0x0012}]},
                        1: {"transitions": []}},
             "rooms": [{0: {"actors": [actor("ACTOR_EN_BOX", 0x0804), actor("ACTOR_OBJ_MOD_SOLID", 0x0100),
                                       actor("ACTOR_EN_ITEM00", 0x0500)]},
                        1: {"actors": [actor("ACTOR_OBJ_TAKARAYA_WALL", 0, (0, 0, 0x45))]}},
                       {0: {"actors": [actor("ACTOR_DOOR_SHUTTER", 0x0012), actor("ACTOR_PLAYER", 0x0FFF)]}}]}
    used = scenekit.flags_used(scene, decoders, names)
    check("both layers read", sorted(used) == [0, 1])
    check("layer 0: switch 0x12 from the door between rooms and room 1's shutter",
          sorted(used[0]["switch"].get(0x12, [])) == [("ACTOR_DOOR_SHUTTER", "door 0"), ("ACTOR_DOOR_SHUTTER", "room 1")])
    check("layer 0: the chest's flag 0x04, in room 0", used[0]["chest"] == {0x04: [("ACTOR_EN_BOX", "room 0")]})
    check("layer 0: the dropped item's collectible flag 0x05", used[0]["collectible"] == {0x05: [("ACTOR_EN_ITEM00",
                                                                                                    "room 0")]})
    check("layer 0: the mod's solid piece is 'undecoded' (its line's params are check_places')",
          used[0]["undecoded"] == {"ACTOR_OBJ_MOD_SOLID": 1})
    check("layer 1: the wall's rot z, and room 1 read from layer 0 (it has no layer 1)",
          sorted(used[1]["switch"]) == [0x12, 0x45])

    print("==> check_places' switch flag of a line, and its note")
    value = check_places.Values(mod, decomp)
    line = {"what": "MODPLACE_ADD", "actorId": check_places.SOLID_ACTOR, "newId": "0"}
    check("a solid piece's switch flag", check_places.switch_flag(
        dict(line, params="MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0x12, 0)"), value) == 0x12)
    check("a solid piece's place flag isn't a switch flag", check_places.switch_flag(
        dict(line, params="MODSOLID_PARAMS(MOD_SOLID_BLOCK, MOD_PLACE_FLAG_X, MODSOLID_PLACE_FLAG)"), value) is None)
    enemy = dict(line, actorId="ACTOR_EN_X")
    check("an enemy's MODENEMY_STAY_SWITCH flag", check_places.switch_flag(
        dict(enemy, params="MODENEMY_PARAMS(MODENEMY_NO_DROP, 0x45, MODENEMY_STAY_SWITCH)"), value) == 0x45)
    check("an enemy's MODENEMY_STAY_PLACE flag isn't a switch flag", check_places.switch_flag(
        dict(enemy, params="MODENEMY_PARAMS(MODENEMY_NO_DROP, MOD_PLACE_FLAG_X, MODENEMY_STAY_PLACE)"), value) is None)
    check("a SKIP has none", check_places.switch_flag(
        dict(line, what="MODPLACE_SKIP", params="MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0x12, 0)"), value) is None)
    note = check_places.shared_flag_note("here", 0x12, "SCENE_X", used, [0])
    check("a note for a flag the scene's actors name", len(note) == 1 and "shared on purpose?" in note[0])
    check("none for one they don't, or on a layer the line isn't on",
          not check_places.shared_flag_note("here", 0x13, "SCENE_X", used, [0])
          and not check_places.shared_flag_note("here", 0x45, "SCENE_X", used, [0]))

    if failures:
        sys.exit(f"test_flags.py: {len(failures)} failed")
    print("All flag checks passed")


if __name__ == "__main__":
    main()
