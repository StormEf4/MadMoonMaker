#!/usr/bin/env python3
"""
Checks the actor traits table (src/code/z_mod_actor.c, see src/mod_actor.h):
- every one of the mod's own actors (`// Mod` in the decomp's include/tables/actor_table.h) has a row, so each new one
  is decided about (a row with no traits, 0, is fine);
- the rows are in actor id order (ModActor_Has searches the table by halves), and an actor's row for any params (a
  params mask of 0) comes after its rows for some params, so none of them is shadowed;
- MOD_ACTOR_NO_STOMP (Link's stomps and bumps never count on it, mod_link.h) is on every row of a boss: one with
  GAME_BOSS, REMAINS or BOSS_SIZED, one whose actor's profile is ACTORCAT_BOSS (read from its source), and the Happy
  Mask Salesman's row (ACTOR_EN_OSN);
- no two traits (mod_actor.h's MOD_ACTOR_* bits before ModActorTraits) share a bit;
- the flat blades' traits go where they mean something: BREAKABLE (a blow breaks it) only on an actor whose profile
  is a prop or a piece of the scene (ACTORCAT_PROP, ACTORCAT_BG); BATS and BATS_BACK (the paddle) never both on one
  row, only on an actor in the lists the paddle searches (ACTORCAT_EXPLOSIVES, ENEMY, PROP), never with GAME_BOSS,
  BOSS_REMAINS, BOSS_SIZED, NO_STOMP or FIGHT_KEEPS (a boss, a mini-boss, a fight's own: never batted away);
- a stand-in (the new actor of a REPLACE line of the scene additions table, src/code/z_mod_place.c) keeps the
  immunities of the one it stands in for (GATHER_IMMUNE, NO_STOMP, SPARED_BY_FIRE, NOT_PERSON): a feature that asks its
  row treats it as the one it's in for;

Usage: check_actor_traits.py <mod dir> <decomp dir>
"""

import re
import sys
from pathlib import Path


# Rows that must have NO_STOMP: a boss's (the traits that say one), and these actors'
STOMP_TRAITS = ("GAME_BOSS", "REMAINS", "BOSS_SIZED")
STOMP_ACTORS = ("ACTOR_EN_OSN",)


def categories(decomp):
    """Each actor's profile category (ACTOR_X: ACTORCAT_Y), read from the overlays' sources in the decomp (the mod's
    copied in by setup)"""
    out = {}
    for src in (decomp / "src/overlays/actors").glob("ovl_*/*.c"):
        text = src.read_text(errors="replace")
        for m in re.finditer(r"ActorProfile \w+ = \{\s*/\*\*/\s*(ACTOR_\w+),\s*/\*\*/\s*(ACTORCAT_\w+)", text):
            out[m.group(1)] = m.group(2)
    return out


# A talk offered: the game's ways for an actor to let Link talk to it (Actor_OfferTalk*, its exchanges and the near
# cylinder's, the schedule kit's SubS_Offer*)
TALK = re.compile(r"\b(?:Actor_OfferTalk\w*|SubS_Offer\w*)\s*\(")
# Talkers the US game never places (in no scene's actor list) nor spawns (no overlay spawns them): no line for them.
# Only shrinks (an actor found played after all gets his line)
def strip_c(text):
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)


def actor_table(decomp):
    """{ACTOR_X: (id, overlay name, whether it's the mod's)} of the actor table"""
    out = {}
    for line in (decomp / "include/tables/actor_table.h").read_text().splitlines():
        m = re.match(r"/\* 0x([0-9A-F]+) \*/ DEFINE_ACTOR\w*\(([^)]*)\)(.*)", line)
        if m:
            args = [a.strip() for a in m.group(2).split(",")]
            if len(args) >= 2:
                out[args[1]] = (int(m.group(1), 16), args[0], "// Mod" in m.group(3))
    return out


def stomp_errors(decomp, rows):
    cats = categories(decomp)
    errors = []
    for actor, _, params, traits in rows:
        names = {n.strip() for n in traits.split("|")}
        why = ([n for n in STOMP_TRAITS if n in names] + (["the Happy Mask Salesman"] if actor in STOMP_ACTORS else [])
               + (["its profile's ACTORCAT_BOSS"] if cats.get(actor) == "ACTORCAT_BOSS" else []))
        if why and "NO_STOMP" not in names:
            errors.append(f"{actor}'s row (params {params}) has no NO_STOMP, which every boss's has ({', '.join(why)}): "
                          "Link never stomps a boss, a mini-boss, a boss's statue, his colossus or the Salesman")
    return errors


def bit_errors(mod):
    text = (mod / "src/mod_actor.h").read_text()
    text = text[:text.index("typedef struct ModActorTraits")]
    seen = {}
    errors = []
    for name, bit in re.findall(r"^#define (MOD_ACTOR_\w+) \(1 << (\d+)\)", text, re.M):
        if bit in seen:
            errors.append(f"{name} takes bit {bit}, {seen[bit]}'s (mod_actor.h): a trait's bit is never reused")
        seen[bit] = name
    return errors


# The flat blades' traits (mod_actor.h): what a blow breaks is a prop or a piece of the scene's; what the paddle bats
# is in the lists it searches, never a boss, a mini-boss or a fight's own
BREAK_CATEGORIES = ("ACTORCAT_PROP", "ACTORCAT_BG")
BAT_CATEGORIES = ("ACTORCAT_EXPLOSIVES", "ACTORCAT_ENEMY", "ACTORCAT_PROP")
BAT_NEVER = ("MOD_ACTOR_GAME_BOSS", "MOD_ACTOR_BOSS_REMAINS", "MOD_ACTOR_BOSS_SIZED", "MOD_ACTOR_NO_STOMP",
             "MOD_ACTOR_FIGHT_KEEPS")


def flat_blade_errors(mod, decomp, rows):
    aliases = dict(re.findall(r"^#define (\w+) (MOD_ACTOR_\w+)$", (mod / "src/code/z_mod_actor.c").read_text(), re.M))
    cats = categories(decomp)
    errors = []
    for actor, _, params, traits in rows:
        names = {aliases.get(n.strip(), n.strip()) for n in traits.split("|")}
        cat = cats.get(actor)
        if "MOD_ACTOR_BREAKABLE" in names and cat not in BREAK_CATEGORIES:
            errors.append(f"{actor}'s row (params {params}) is BREAKABLE, but its profile is {cat}: a blow breaks a "
                          "prop or a piece of the scene (ACTORCAT_PROP, ACTORCAT_BG), the struck notes' kind")
        bats = names & {"MOD_ACTOR_BATS", "MOD_ACTOR_BATS_BACK"}
        if len(bats) > 1:
            errors.append(f"{actor}'s row (params {params}) is both BATS and BATS_BACK: batted, it goes into the sky "
                          "or comes back down, one or the other")
        if bats and cat not in BAT_CATEGORIES:
            errors.append(f"{actor}'s row (params {params}) is batted ({', '.join(sorted(bats))}), but its profile is "
                          f"{cat}: the paddle searches the explosives, the enemies and the props")
        never = sorted(names & set(BAT_NEVER))
        if bats and never:
            errors.append(f"{actor}'s row (params {params}) is batted ({', '.join(sorted(bats))}) and "
                          f"{', '.join(never)}: a boss, a mini-boss or a fight's own is never batted away")
    return errors


# What a stand-in keeps of the one it stands in for (its row's names, z_mod_actor.c's aliases)
STAND_IN_KEEPS = ("JOY", "NO_STOMP", "NO_FIRE", "NOT_PERSON")


def stand_in_errors(mod, rows):
    traits = {}
    for actor, _, _, names in rows:
        traits.setdefault(actor, set()).update(n.strip() for n in names.split("|"))
    place = (mod / "src/code/z_mod_place.c").read_text()
    errors = []
    for old, new in re.findall(r"\{\s*MODPLACE_REPLACE,\s*\w+,\s*\w+,\s*\w+,\s*(ACTOR_\w+),\s*(ACTOR_\w+)", place):
        lost = [n for n in STAND_IN_KEEPS if n in traits.get(old, set()) and n not in traits.get(new, set())]
        if lost:
            errors.append(f"{new}, a stand-in for {old} (a REPLACE line of z_mod_place.c), has no {', '.join(lost)}: "
                          "it keeps the immunities of the one it stands in for")
    return errors


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2])
    table = (decomp / "include/tables/actor_table.h").read_text()
    order = {}
    ours = []
    for line in table.splitlines():
        m = re.match(r"/\* 0x([0-9A-F]+) \*/ DEFINE_ACTOR\w*\(([^)]*)\)(.*)", line)
        if not m:
            continue
        args = [a.strip() for a in m.group(2).split(",")]
        actor = args[0] if args[0].startswith("ACTOR_") else args[1]
        order[actor] = int(m.group(1), 16)
        if "// Mod" in m.group(3):
            ours.append(actor)

    rows = re.findall(r"\{ (ACTOR_\w+), (\w+), (\w+), ([^}]*)\}", (mod / "src/code/z_mod_actor.c").read_text())
    errors = []
    have = set()
    last = -1
    anyParams = set()
    for actor, mask, _, _ in rows:
        if actor not in order:
            errors.append(f"{actor} isn't in the actor table")
            continue
        if order[actor] < last:
            errors.append(f"{actor} is out of order: the rows go in actor id order (0x{order[actor]:03X})")
        last = order[actor]
        if actor in anyParams:
            errors.append(f"{actor} has a row after its row for any params, which always matches first")
        if mask == "0":
            anyParams.add(actor)
        have.add(actor)
    for actor in ours:
        if actor not in have:
            errors.append(f"{actor} (one of the mod's actors) has no row: give it one, with 0 if nothing treats it "
                          "specially")
    errors += stomp_errors(decomp, rows)
    errors += bit_errors(mod)
    errors += flat_blade_errors(mod, decomp, rows)
    errors += stand_in_errors(mod, rows)
    for e in errors:
        print(f"error: actor traits table (src/code/z_mod_actor.c): {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"{len(rows)} rows, {len(ours)} of the mod's actors")


if __name__ == "__main__":
    main()
