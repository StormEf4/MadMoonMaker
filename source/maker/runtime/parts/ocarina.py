"""
The runtime's places for Ocarina of Time's creatures and bosses by their own code (maker/README.md, "Ocarina of Time's
creatures"): SLOTS empty rows at the end of the game's actor table (ACTOR_MAKER_OCARINA_0 on), which
z_mod_maker_ocarina.c points at a project's own overlays once they're filled from the player's Ocarina ROM; their host,
En_Maker_Ocarina, started by the kit's new-actor and its code the runtime's own; and the game's few places that ask
about them: an actor loaded (the host in first), a blow on one (by that game's rules), and what that game keeps in its
save that this one hasn't, kept in memory after this one's.
"""

import json
import re

BUDGET = """\
    "ovl_En_Maker_Ocarina": 16384,          # The host of Ocarina's creatures: what their code calls that this game
                                            # hasn't, in a scene with one of them; set by the maker's ocarina part
"""

# The row tools/kit.py new-module wrote for maker_ocarina, and the runtime's
ROW_NEW_MODULE = (r'    // [^\n]*\n    MOD_MODULE\("maker_ocarina"\)\n        MODHOOK_AT\(onSceneStart, '
                  r'ModMakerOcarina_OnSceneStart\), MODHOOK_AT\(onCycleReset, ModMakerOcarina_OnCycleReset\),\n        '
                  r'MODHOOK_AT\(frameWorld, ModMakerOcarina_UpdateWorld\),\n')
ROW = ("    // Ocarina of Time's creatures (mod_maker_ocarina.h): their host is gone with the scene it was in\n"
       "    MOD_MODULE(\"maker_ocarina\")\n"
       "        MODHOOK_AT(onSceneStart, ModMakerOcarina_OnSceneStart),\n"
       "        MODHOOK_AT(frameWorld, ModMakerOcarina_UpdateWorld),\n")

HOOKS_H_OLD = "s32 ModHooks_DayNumber(void* dest);\n"
HOOKS_H_NEW = HOOKS_H_OLD + """\
// Ocarina of Time's creatures by their own code (the Zelda maker's: mod_maker_ocarina.h). Actor_LoadOverlay, first:
// whether actor `index` may be loaded (one of them only with their host in). CollisionCheck_AC, an AT collider about to
// be tested against an AC one (`vs` the game's test of the two), and CollisionCheck_ApplyDamage, a blow landed: true when
// the one struck is one of theirs, and it was done by that game's rules. (The colliders are the game's Collider and
// ColliderElement)
struct ActorContext;
s32 ModHooks_MayLoad(struct ActorContext* actorCtx, s32 index);
s32 ModHooks_Strikes(struct PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs);
s32 ModHooks_Hurts(struct PlayState* play, void* col, void* elem);
"""
HOOKS_C_OLD = "s32 ModHooks_DayScreen(GraphicsContext* gfxCtx, void** left, void** right) {\n"
HOOKS_C_NEW = """s32 ModHooks_MayLoad(ActorContext* actorCtx, s32 index) {
    return ModMakerOcarina_MayLoad(actorCtx, index);
}

s32 ModHooks_Strikes(PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs) {
    return ModMakerOcarina_Strikes(play, colChkCtx, atCol, acCol, vs);
}

s32 ModHooks_Hurts(PlayState* play, void* col, void* elem) {
    return ModMakerOcarina_Hurts(play, col, elem);
}

""" + HOOKS_C_OLD

EDITS = [
    ("decomp/src/code/z_actor.c",
     "    ActorProfile* profile;\n\n"
     "    overlaySize = (uintptr_t)overlayEntry->vramEnd - (uintptr_t)overlayEntry->vramStart;\n",
     "    ActorProfile* profile;\n\n"
     "    // Mod: one of Ocarina of Time's only with their host in\n"
     "    if (!ModHooks_MayLoad(actorCtx, index)) {\n"
     "        return NULL;\n"
     "    }\n\n"
     "    overlaySize = (uintptr_t)overlayEntry->vramEnd - (uintptr_t)overlayEntry->vramStart;\n"),
    ("decomp/src/code/z_collision_check.c",
     "                sACVsFuncs[atCol->shape][acCol->shape](play, colChkCtx, atCol, acCol);\n",
     "                // Mod: a creature of Ocarina of Time's is struck by that game's rules\n"
     "                if (!ModHooks_Strikes(play, colChkCtx, atCol, acCol, sACVsFuncs[atCol->shape][acCol->shape])) {\n"
     "                    sACVsFuncs[atCol->shape][acCol->shape](play, colChkCtx, atCol, acCol);\n"
     "                }\n"),
    ("decomp/src/code/z_collision_check.c",
     "    if (!(elem->acElemFlags & ACELEM_HIT) || (elem->acElemFlags & ACELEM_NO_DAMAGE)) {\n"
     "        return;\n"
     "    }\n\n"
     "    atCol = elem->acHit;\n",
     "    if (!(elem->acElemFlags & ACELEM_HIT) || (elem->acElemFlags & ACELEM_NO_DAMAGE)) {\n"
     "        return;\n"
     "    }\n"
     "    // Mod: a creature of Ocarina of Time's is hurt by that game's rules\n"
     "    if (ModHooks_Hurts(play, col, elem)) {\n"
     "        return;\n"
     "    }\n\n"
     "    atCol = elem->acHit;\n"),
    # What Ocarina's save has and this game's hasn't (mod_maker_ocarina.h's ModMakerOcarinaSave), past the end of what's
    # saved: SaveContext_Init zeroes it with the rest
    ("decomp/include/z64save.h",
     "    /* 0x48CA */ u8 masksGivenOnMoon[27];     // bit-packed, masks given away on the Moon. \"mask_mask_bit\"\n",
     "    /* 0x48CA */ u8 masksGivenOnMoon[27];     // bit-packed, masks given away on the Moon. \"mask_mask_bit\"\n"
     "    s32 ocarina[0x3B]; // Mod: what Ocarina of Time's creatures ask of that game's save (mod_maker_ocarina.h)\n"),
]


def commands(kit):
    kit.kit("new-module", "maker_ocarina", "--about", "the Zelda maker's creatures of Ocarina of Time's by their own "
            "code: their rows of the actor table and the way to what they call")
    kit.kit("new-actor", "En_Maker_Ocarina", "--kind", "prop", "--plain", "--manual-by-kit", "part", "--about",
            "the Zelda maker's host of Ocarina of Time's creatures: what their own code calls that this game hasn't")


def edits(kit):
    slots = int(re.search(r"^#define MOD_MAKER_OCARINA_SLOTS (\d+)", kit.read("src/mod_maker_ocarina.h"), re.M).group(1))
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Ocarina": [^\n]*\n', lambda m: BUDGET)
    kit.sub("src/code/z_mod_hooks.c", ROW_NEW_MODULE, lambda m: ROW)
    kit.edit("src/mod_hooks.h", HOOKS_H_OLD, HOOKS_H_NEW)
    kit.edit("src/code/z_mod_hooks.c", HOOKS_C_OLD, HOOKS_C_NEW)
    # Their rows of the actor table, past the game's own and the mod's
    table = kit.read("decomp/include/tables/actor_table.h").rstrip("\n") + "\n"
    first = int(re.findall(r"^/\* 0x([0-9A-F]+) \*/ DEFINE_ACTOR", table, re.M)[-1], 16) + 1
    kit.write("decomp/include/tables/actor_table.h", table +
              "// The Zelda maker's creatures of Ocarina of Time's (its runtime only, maker/runtime/parts/ocarina.py):\n"
              "// empty until z_mod_maker_ocarina.c gives them their files\n" +
              "".join(f"/* 0x{first + n:03X} */ DEFINE_ACTOR_UNSET(ACTOR_MAKER_OCARINA_{n})\n" for n in range(slots)))
    for rel, old, new in EDITS:
        kit.edit(rel, old, new)
    kit.kit("save-patch")


MANIFEST_INCLUDES = ["mod_maker_ocarina.h", "overlays/actors/ovl_En_Maker_Ocarina/z_en_maker_ocarina.h"]
MANIFEST = [(e, e) for e in (
    "MOD_MAKER_TABLE_OCARINA", "sizeof(ModMakerOcarinaRec)", "MOD_MAKER_OCARINA_SLOTS", "ACTOR_MAKER_OCARINA_0",
    "ACTOR_EN_MAKER_OCARINA", "sizeof(EnMakerOcarina)", "sizeof(ModMakerOcarinaData)",
    "sizeof(ModMakerOcarinaLights)", "MOD_MAKER_OCARINA_LIGHTS",
    "offsetof(ModMakerOcarinaData, damage)", "offsetof(ModMakerOcarinaData, dropIds)",
    "offsetof(ModMakerOcarinaData, dropCounts)",
    "sizeof(PlayState)", "offsetof(SaveContext, ocarina)", "sizeof(Player)")]


def manifest_sections(decomp, elf):
    """"ocarina": {a function or a thing of the game's that Ocarina's creatures' code names: its address}: the names
    makerkit's list of their numbers asks for (maker/makerkit/oot_actors.json), the host's through its calls"""
    made = decomp.parent / "maker/makerkit/oot_actors.json"
    calls = re.findall(r"^OCARINA_CALL\((\w+)\)", (decomp.parent / "src/mod_maker_ocarina_calls.def").read_text(), re.M)
    out = {f"host:{name}": elf.addr("gModMakerOcarinaCalls") + 8 * i for i, name in enumerate(calls)}
    if made.exists():
        for name in json.loads(made.read_text())["names"]:
            if not name.startswith("host:"):
                out[name] = elf.addr(name)
            elif name not in out:
                raise SystemExit(f"ocarina: oot_actors.json asks for {name}, no line of mod_maker_ocarina_calls.def")
    return {"ocarina": out}
