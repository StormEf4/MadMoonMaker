#!/usr/bin/env python3
"""
The hook surface: what the lines the patch adds to the game's own C files may reach of the mod. The game calls the
mod through the lifecycle dispatcher (ModHooks_*, src/mod_hooks.h) and asks it the registries' and the kit's
questions (QUERIES below); anything else of the mod's (a Mod<Feature>_* function, a gMod* global) named in a vanilla
file is a hook a feature added for itself, which the dispatcher or a registry should carry instead.

Today's such names are in ALLOWED, by file with their count, and that list may only shrink: a new one fails, and so
does an allowed one that's gone (lower or remove its line, so the list stays exact).

A game person's talk is never a line of the person's own (TALK below): what a person of the game's says to one of the
mod's items is a line of src/mod_reactions.def, and anything else it says of the mod's a line of src/mod_voices.def,
both claimed by the dispatcher's onTalk rows as Player takes its offer (src/mod_voice.h). So no added line in a game
actor's overlay (Player's aside) names the item registry, and Player's talk handler, Player_ActionHandler_Talk, adds
only its one line, ModHooks_TalkStart.

Only added lines count (from the patch's hunks, read in the patched file so comments are known), and comments and
strings don't. Names the patch defines in the file itself (Player_ModSetDriving) aren't the mod's.

Link's draw only asks (LIMB_DRAWS below): the patch's added lines in Player's draw and his limb callbacks, and the
dispatcher's drawLink rows, never draw (no display list, segment or matrix of their own): what's worn on him is drawn by
the wear kit after his skeleton, at the matrices it took (ModWear_DrawLink, src/mod_wear.h), and another body is drawn
by the body kit around Player's own skeleton draw (ModBody_DrawBegin and _DrawEnd, src/mod_body.h: the second drawer,
which lends segment 0x0E and the limbs' lists), its items in his hands through the frames the limb callback asks
(ModBodyItem_FrameBegin, _FrameEnd and _Vec, src/mod_body_item.h). Each of the body kit's questions is asked at its one
place only (BODY_SITES below).

The mod's state the patch keeps in the game's own structs counts too: a field the patch's header hunks add to one of
the game's structs, and any member named mod<Name> (the hookshot's, once ArmsHook's: now the hookshot kit's own,
src/kit/mod_hook.inc.c), read or written in an added line (`->field` or `.field`), is a use of the mod, counted like a
name under its field's name (".modField"). A new struct the patch adds is reached through its field,
so its own members aren't counted again.

The dispatcher's points (HOST_LINES below): every point of ModHookPoint has its type (ModHook_<point>) and a host in
z_mod_hooks.c that walks its rows; every host is called, from a line the patch adds or from the mod's own code; and a
host whose point is one place of the game's (onSceneEnter's, Play_Init before the scene's file is read) is called from
an added line in that function.

Usage: check_hooks.py <mod dir> <decomp dir>   (the decomp with the patches applied, as setup.sh leaves it)
"""

import re
import subprocess
import sys
from pathlib import Path

from check_kit_calls import strip_c

# The dispatcher, the item registry (the mod's items on the C buttons and in the pause menu; a person of the game's
# reacting to one of them is a line of its reactions table, said through the onTalk rows: TALK), and the registry and kit
# queries the game's code may ask (the input arbiter's: A and B's labels, whether the game may use a button, who has an
# idle claim of A and whether it takes the lock-on's hops too; Link's movement requests', mod_link.h: what's asked of his
# movement, whether a body's drive has him on the ground (Player's slope slide gives way to it), whether a body's moves
# ask him settled out of a lock-on's walk or his guard (ModLink_Settles), and what he is as
# Player's update ends); the hookshot kit's state, ModHookshot_*, the overlay kit src/kit/mod_hook.inc.c that ovl_Arms_Hook
# includes: what the mod's hookshot keeps between frames, kept on the mod's side instead of in ArmsHook); the wear kit's
# three on Link's draw (his fist, a limb's matrix taken, what's worn drawn after his skeleton: mod_wear.h), the blade
# registry's (B's item, a blow's damage, reach and dulling, the B icon, the pause menu's name and the blade slot:
# mod_blade.h) and the body kit's (mod_body.h, mod_body_item.h: each only at its one place, BODY_SITES), each by its
# exact name
QUERIES = re.compile(r"ModHooks_\w+|ModItem_\w+|ModInput_Label\w*|ModInput_GameMay|ModInput_IdleOwner|ModActor_Has"
                     r"|ModActor_LineHits|ModLink_CanAct|ModAbility_\w+|ModBoss_FightOn"
                     r"|ModBoss_FightOnBesides|ModBoss_TimeStopped|ModBoss_PlayerSituation|ModBoss_ItemBlocked"
                     r"|ModHold_Kind|ModLink_MoveStart|ModLink_MoveScale|ModLink_MoveEnd|ModHookshot_\w+"
                     r"|ModLink_DrivesGround|ModLink_Settles|ModInput_IdleHops"
                     r"|ModWear_Fist|ModWear_Limb|ModWear_DrawLink"
                     r"|ModBlade_BItem|ModBlade_Damage|ModBlade_Reach|ModBlade_Dulls|ModBlade_LoadIcon|ModBlade_LoadName"
                     r"|ModBlade_SlotShown|ModBlade_SlotFlat|ModBlade_BFlat|ModBlade_SlotRefused|ModBlade_SlotIcon"
                     r"|ModBlade_SlotCursorItem|ModBlade_ChooseNext"
                     r"|ModBody_Age|ModBody_DrawBegin|ModBody_DrawEnd|ModBody_SkeletonForm|ModBody_Native"
                     r"|ModBodyItem_FrameBegin|ModBodyItem_FrameEnd|ModBodyItem_Vec")
MOD_NAME = re.compile(r"\b(Mod[A-Z][A-Za-z0-9]*_\w+|gMod\w+)\b")
# The mod's state in the game's structs, by its name alone (the header hunks' fields are added to these)
MOD_FIELD = re.compile(r"mod[A-Z]\w*")

# Link's draw: the game's functions in which the patch's added lines only ask (by file), and what drawing is
LIMB_DRAWS = {
    "src/code/z_player_lib.c": ("Player_DrawImpl", "Player_OverrideLimbDrawGameplayDefault",
                                "Player_OverrideLimbDrawGameplayFirstPerson", "Player_PostLimbDrawGameplay"),
}
GFX = re.compile(r"\b(gSP\w+|gDP\w+|gs[SD]P\w+|OPEN_DISPS|CLOSE_DISPS|Matrix_Put|Matrix_Get|Matrix_Push|Matrix_Pop"
                 r"|MATRIX_FINALIZE_AND_LOAD|Gfx_\w+|POLY_(?:OPA|XLU)_DISP)\b")
FUNC_START = re.compile(r"^[A-Za-z_][\w \*]*?\b(\w+)\([^;]*$")

# The body kit's questions in the patch (mod_body.h, mod_body_item.h): each asked only in its function of the game's, and
# that many times; no other added line names it. (file, function, count) by name. ModBody_Shown isn't one: the patch
# asks ModBody_Native, its macro, and the mod's own code the rest
BODY_SITES = {
    "ModBody_Age": ("src/overlays/actors/ovl_player_actor/z_player.c", "Player_Init", 1),
    "ModBody_DrawBegin": ("src/code/z_player_lib.c", "Player_DrawImpl", 1),
    "ModBody_DrawEnd": ("src/code/z_player_lib.c", "Player_DrawImpl", 1),
    "ModBody_SkeletonForm": ("src/code/z_player_lib.c", "Player_AdjustSingleLeg", 1),
    "ModBody_Native": ("src/code/z_player_lib.c", "Player_PostLimbDrawGameplay", 1),
    # The held item's, the bowstring's and the mask's frames (MODBODY_SITE_HELD, _BOWSTRING, _FACE)
    "ModBodyItem_FrameBegin": ("src/code/z_player_lib.c", "Player_PostLimbDrawGameplay", 3),
    "ModBodyItem_FrameEnd": ("src/code/z_player_lib.c", "Player_PostLimbDrawGameplay", 3),
    # The arrow's place and the hookshot's two (MODBODY_SITE_ARROW, _HOOKSHOT)
    "ModBodyItem_Vec": ("src/code/z_player_lib.c", "Player_PostLimbDrawGameplay", 3),
}

# A game person's talk (src/mod_voice.h): Player's talk handler adds only its onTalk line, and no game actor's overlay
# (Player's aside) names the item registry: a person's words to one of the mod's items are a src/mod_reactions.def line
TALK_HANDLER = ("src/overlays/actors/ovl_player_actor/z_player.c", "Player_ActionHandler_Talk", {"ModHooks_TalkStart"})
TALK_ACTORS = "src/overlays/actors/"
TALK_ITEM = re.compile(r"\bModItem_\w+")

# The dispatcher's points (src/mod_hooks.h's ModHookPoint): each has its function's type (ModHook_<point>) and a host
# in z_mod_hooks.c that walks its rows (MODHOOK_FN(h, <point>)), and each host (a ModHooks_* defined there) is called
# from a line the patch adds, or from the mod's own code (ModHooks_OnMoonCrashAfter's onSaveRead). A point whose host
# must be called from one place of the game's names it here, (file, function): an added line there calls it
HOST_LINES = {
    # onSceneEnter: Play_Init, before the scene's file is read (a scene of another game's turned away before it loads)
    "ModHooks_OnSceneEnter": ("src/code/z_play.c", "Play_Init"),
}

# A type just before a name: its definition or declaration, not a call
TYPED = r"\b(void|s32|u32|s16|u16|s8|u8|f32)\s*\**\s*$"

# Today's direct uses: (file, name): count. May only shrink.
ALLOWED = {
    # None left: the hookshot's state in ArmsHook (patch-tools-check-hooks-fields) is the mod's own now (the hookshot
    # kit, src/kit/mod_hook.inc.c)
}


def added_fields(patch, decomp):
    """The fields the patch's header hunks add to the game's own structs: a member declared in an added line (not
    inside a struct the patch adds itself) whose name the game's own header doesn't have"""
    fields = set()
    path, new_struct, vanilla = None, 0, ""
    for text in patch.splitlines():
        if text.startswith("+++ "):
            path = text[6:] if text.startswith("+++ b/") and text.endswith(".h") else None
            new_struct = 0
            if path is not None:
                vanilla = strip_c(subprocess.run(["git", "-C", str(decomp), "show", "HEAD:" + path],
                                                 capture_output=True, text=True).stdout)
            continue
        if path is None or not text.startswith("+") or text.startswith("+++"):
            continue
        code = strip_c(text[1:]).strip()
        if new_struct:
            new_struct += code.count("{") - code.count("}")
            continue
        if re.match(r"(typedef\s+)?(struct|union)\b[^;]*\{", code):
            new_struct = code.count("{") - code.count("}")
            continue
        m = re.match(r"(?!extern\b|typedef\b|return\b|#)[A-Za-z_][\w\s\*]*?[\s\*](\w+)\s*"
                     r"(?:\[[^\]]*\]\s*)*(?::\s*\d+\s*)?;$", code)
        if m and "(" not in code and not re.search(r"\b" + m.group(1) + r"\b", vanilla):
            fields.add(m.group(1))
    return fields


def added_lines(patch, ext=".c"):
    """file: [line numbers in the patched file] for every line the patch adds to a .c file"""
    added = {}
    path, line = None, 0
    for text in patch.splitlines():
        if text.startswith("+++ "):
            path = text[6:] if text.startswith("+++ b/") and text.endswith(ext) else None
            continue
        if path is None or text.startswith("--- "):
            continue
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", text)
        if m:
            line = int(m.group(1))
        elif text.startswith("+"):
            added.setdefault(path, []).append(line)
            line += 1
        elif text.startswith(" "):
            line += 1
    return added


def enclosing_function(code, n):
    """The name of the top-level function the (stripped) file's line n is in, or None"""
    for i in range(n - 1, -1, -1):
        line = code[i]
        if line.startswith("}"):
            return None
        m = FUNC_START.match(line)
        if m:
            return m.group(1)
    return None


def function_body(code, name):
    """The (stripped) text of `name`'s definition in a file, or None"""
    m = re.search(r"^[A-Za-z_][\w \*]*?\b" + name + r"\([^;{]*\)\s*\{", code, re.M)
    if not m:
        return None
    depth, i = 1, m.end()
    while depth and i < len(code):
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i]


def limb_draws(mod, decomp, added):
    """Errors for drawing in Link's draw: a gfx call in a patch line added inside LIMB_DRAWS's functions, or in a
    drawLink row of the dispatcher's"""
    errors = []
    for path, funcs in LIMB_DRAWS.items():
        code = strip_c((decomp / path).read_text()).split("\n")
        for n in added.get(path, []):
            func = enclosing_function(code, n)
            if func in funcs and GFX.search(code[n - 1]):
                errors.append(f"{path}:{n}: the patch draws in {func} ({GFX.search(code[n - 1]).group(1)}): Link's "
                              "draw only asks (ModWear_Fist, _Limb); what's worn is drawn after his skeleton by "
                              "ModWear_DrawLink at the matrix it took")
    hooks = strip_c((mod / "src/code/z_mod_hooks.c").read_text())
    rows = re.findall(r"MODHOOK_AT\(\s*drawLink\s*,\s*(\w+)\s*\)", hooks)
    sources = {f: strip_c(f.read_text()) for f in sorted((mod / "src/code").glob("z_mod_*.c"))}
    for row in rows:
        found = False
        for f, code in sources.items():
            body = function_body(code, row)
            if body is None:
                continue
            found = True
            m = GFX.search(body)
            if m:
                errors.append(f"{f.relative_to(mod)}: {row}, a drawLink row, draws ({m.group(1)}): a drawLink row "
                              "only asks (ModWear_On); the wear kit draws after Link's skeleton")
        if not found:
            errors.append(f"src/code/z_mod_hooks.c: the drawLink row {row} isn't defined in a src/code/z_mod_*.c")
    return errors, len(rows)


def talk_sites(decomp, added):
    """Errors for a game person's talk reached any way but the onTalk rows: a line Player's talk handler adds that
    isn't ModHooks_TalkStart's, and the item registry named in a game actor's overlay"""
    errors = []
    path, func, names = TALK_HANDLER
    code = strip_c((decomp / path).read_text()).split("\n")
    found = False
    for n in added.get(path, []):
        if enclosing_function(code, n) != func:
            continue
        used = set(MOD_NAME.findall(code[n - 1]))
        found |= bool(used & names)
        if used - names:
            errors.append(f"{path}:{n}: {func} adds {', '.join(sorted(used - names))}: whom Link talks to is the "
                          "dispatcher's onTalk rows' (ModHooks_TalkStart), never a feature's own line there")
    if not found:
        errors.append(f"{path}: {func} doesn't ask ModHooks_TalkStart: the onTalk rows (src/mod_voice.h) are never "
                      "asked")
    for path, lines in sorted(added.items()):
        if not path.startswith(TALK_ACTORS) or path.startswith(TALK_ACTORS + "ovl_player_actor/"):
            continue
        code = strip_c((decomp / path).read_text()).split("\n")
        for n in lines:
            m = TALK_ITEM.search(code[n - 1])
            if m:
                errors.append(f"{path}:{n}: a game actor asks {m.group(0)}: what a person of the game's says to one "
                              "of the mod's items is a line of src/mod_reactions.def, said through the onTalk rows "
                              "(ModItem_OnTalk), never a line of its own")
    return errors


def body_sites(decomp, added):
    """Errors for a body kit question (BODY_SITES) the patch asks anywhere but its one function, or a count off"""
    errors = []
    seen = {}
    for path, lines in sorted(added.items()):
        code = strip_c((decomp / path).read_text()).split("\n")
        for n in lines:
            for name in re.findall(r"\b(" + "|".join(BODY_SITES) + r")\b", code[n - 1]):
                where = (path, enclosing_function(code, n))
                if where != BODY_SITES[name][:2]:
                    errors.append(f"{path}:{n}: {name} asked in {where[1]}: the body kit's questions are asked only "
                                  f"at their one place ({BODY_SITES[name][1]}, check_hooks.py's BODY_SITES)")
                seen[name] = seen.get(name, 0) + 1
    for name, (path, func, count) in BODY_SITES.items():
        if seen.get(name, 0) != count:
            errors.append(f"{path}: {func} asks {name} {seen.get(name, 0)} times, not {count}: change the patch "
                          "back, or BODY_SITES with the reason")
    return errors


def points(mod, decomp, patch):
    """Errors for a dispatcher point with no type or no host, a host nobody calls, and a HOST_LINES host not called
    from its place of the game's; and the number of points"""
    errors = []
    header = strip_c((mod / "src/mod_hooks.h").read_text())
    hooks = strip_c((mod / "src/code/z_mod_hooks.c").read_text())
    enum = re.search(r"typedef\s+enum\s+ModHookPoint\s*\{(.*?)\}", header, re.S)
    names = re.findall(r"\bMODHOOK_(\w+)\b", enum.group(1)) if enum else []
    names = [n for n in names if n != "COUNT" and not n.isupper()]
    for name in names:
        if not re.search(r"\(\s*\*\s*ModHook_" + name + r"\s*\)", header):
            errors.append(f"src/mod_hooks.h: the point {name} has no type: typedef its function as ModHook_{name}")
        if not re.search(r"\bMODHOOK_FN\s*\(\s*\w+\s*,\s*" + name + r"\s*\)", hooks):
            errors.append(f"src/code/z_mod_hooks.c: the point {name} has no host: a ModHooks_* that walks its rows "
                          f"(MODHOOK_EACH, MODHOOK_FN(h, {name}))")
    added = added_lines(patch)
    calls = set()
    for path, lines in added.items():
        code = strip_c((decomp / path).read_text()).split("\n")
        for n in lines:
            calls |= set(re.findall(r"\b(ModHooks_\w+)\s*\(", code[n - 1]))
    for f in sorted((mod / "src").rglob("*.c")):
        code = strip_c(f.read_text())
        # (A call, not its definition or a declaration: no type before the name)
        calls |= {m.group(1) for m in re.finditer(r"\b(ModHooks_\w+)\s*\(", code)
                  if not re.search(TYPED, code[max(0, m.start() - 40):m.start()])}
    for host in sorted(set(re.findall(r"^\s*\w[\w\s\*]*?\b(ModHooks_\w+)\s*\([^;]*\)\s*\{", hooks, re.M))):
        if host not in calls:
            errors.append(f"src/code/z_mod_hooks.c: {host} is called from nowhere: a line the patch adds (saved with "
                          "tools/kit.py save-patch) calls it at its point")
    for host, (path, func) in HOST_LINES.items():
        code = strip_c((decomp / path).read_text()).split("\n") if (decomp / path).exists() else []
        if not any(re.search(r"\b" + host + r"\s*\(", code[n - 1]) and enclosing_function(code, n) == func
                   for n in added.get(path, [])):
            errors.append(f"{path}: {func} doesn't call {host} in a line the patch adds: its point is never reached "
                          "(edit the decomp's file, then tools/kit.py save-patch)")
    return errors, len(names)


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2])
    patch = "".join(p.read_text() for p in sorted((mod / "patches").glob("*.patch")))
    fields = added_fields(patch, decomp)
    member = re.compile(r"(?:->|\.)\s*(" + "|".join(sorted(fields) + [MOD_FIELD.pattern]) + r")\b")
    counts, where = {}, {}
    for path, lines in sorted(added_lines(patch).items()):
        code = strip_c((decomp / path).read_text()).split("\n")
        for n in lines:
            names = [name for name in MOD_NAME.findall(code[n - 1]) if not QUERIES.fullmatch(name)]
            names += ["." + name for name in member.findall(code[n - 1])]
            for name in names:
                counts[(path, name)] = counts.get((path, name), 0) + 1
                where.setdefault((path, name), []).append(n)

    errors, draw_rows = limb_draws(mod, decomp, added_lines(patch))
    errors += talk_sites(decomp, added_lines(patch))
    errors += body_sites(decomp, added_lines(patch))
    point_errors, point_count = points(mod, decomp, patch)
    errors += point_errors
    for key in sorted(set(counts) | set(ALLOWED)):
        path, name = key
        have, allowed = counts.get(key, 0), ALLOWED.get(key, 0)
        if have > allowed:
            lines = ", ".join(str(n) for n in where[key])
            errors.append(f"{path}:{lines}: the patch uses {name} ({have}, {allowed} allowed): the game reaches "
                          "the mod through a ModHooks_* row (src/code/z_mod_hooks.c) or a registry query, not a "
                          "feature's own hook" + (" (the mod's state in a struct of the game's: a registry or the "
                                                  "mod's own state, asked through a query)" if name[0] == "." else ""))
        elif have < allowed:
            errors.append(f"{path}: {name}: {allowed} allowed but {have} left: lower its line in ALLOWED "
                          "(tools/check_hooks.py), so the list stays exact")
    for e in errors:
        print(f"error: hook surface: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {sum(len(v) for v in added_lines(patch).values())} added lines in vanilla C files, "
          f"{sum(counts.values())} allowed direct uses of the mod left; Link's draw and its {draw_rows} drawLink rows "
          f"only ask; a game person's talk only through the onTalk rows; {point_count} points, each typed, hosted "
          f"and called ({', '.join(HOST_LINES)} from its place)")


if __name__ == "__main__":
    main()
