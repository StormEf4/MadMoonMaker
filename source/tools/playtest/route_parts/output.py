"""
Output: the rendered pass's numbers, a PNG, the report's verdict and its Markdown.

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# Output


N64_SCREEN = (320, 240)  # The game's screen, which the rendered pass's window scales (Rice: 1:1 at 320 by 240)
RECT_LIT = 64  # Luminance a pixel of a region counts as lit from
RECT_WARM = 40  # How far each of a pixel's channels may be from a region's colour to count as it
RECT_CHANGED = 24  # How far a pixel's channel moves to count as changed since the last read


def rect_numbers(w, h, rgb, x, y, rw, rh, colour=None, prev=None):
    """Runner.screen_rect's numbers for a picture `w` by `h` (RGB bytes, bottom row first, as emu.read_screen gives
    it) and a region in the N64's screen: ({lit, warm, changed}, its pixels for the next read's `changed`). warm is None
    without a colour, changed None without a last read"""
    sx, sy = w / N64_SCREEN[0], h / N64_SCREEN[1]
    pixels = []
    for py in range(y, y + rh):
        row = h - 1 - min(h - 1, int(py * sy))
        for px in range(x, x + rw):
            i = 3 * (row * w + min(w - 1, int(px * sx)))
            pixels.append((rgb[i], rgb[i + 1], rgb[i + 2]))
    n = max(1, len(pixels))
    lit = sum(1 for p in pixels if (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000 >= RECT_LIT) / n
    warm = None if colour is None else \
        sum(1 for p in pixels if all(abs(a - b) <= RECT_WARM for a, b in zip(p, colour))) / n
    changed = None if prev is None or len(prev) != len(pixels) else \
        sum(1 for p, q in zip(pixels, prev) if max(abs(a - b) for a, b in zip(p, q)) > RECT_CHANGED) / n
    return ({"lit": round(lit, 3), "warm": None if warm is None else round(warm, 3),
             "changed": None if changed is None else round(changed, 3)}, pixels)


def write_png(path, w, h, rgb):
    """An RGB picture (bottom row first, as glReadPixels gives it) as a PNG"""
    rows = [b"\0" + rgb[(h - 1 - y) * w * 3:(h - y) * w * 3] for y in range(h)]

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def reproduce(report):
    """The command that plays this run again, frame for frame (its seed: the core's interrupt jitter), or None (a run
    with nothing to reproduce it by: the self-test's, or one from before the seed was recorded)"""
    emu = report.get("emulator") or {}
    route = report.get("route")
    if route not in ROUTES:
        return None
    cmd = "scripts/playtest.sh" + ("" if route == "normal" else f" --route {route}")
    if report.get("only"):
        cmd += " --only '" + report["only"].replace("'", "'\\''") + "'"
    if emu.get("cpu") not in (None, "dynarec"):
        cmd += f" --cpu {emu['cpu']}"
    if emu.get("jitter") is False:
        return cmd + " --no-jitter"
    if emu.get("seed") is None:
        return None
    return cmd + f" --seed {emu['seed']}"


def verdict(report):
    """The run in one line (the CI build's Play test job prints it)"""
    f = report.get("failure")
    line = f"Play test ({report['route']}): {report['result']}"
    if report["result"] == "running":
        line += (f": stopped mid-run, at step {report['emulator'].get('step')} (frame "
                 f"{report['emulator'].get('frames')}): the emulator's process ended without a report")
    if f:
        line += f": {f['kind']} at step {f['step']}: {f['message']}"
    skipped = [s for s in report.get("steps", []) if s.get("result") == "skip"]
    if skipped:
        rom = [s["name"] for s in skipped if s.get("skip_kind") == "rom"]
        emulator = [s["name"] for s in skipped if s.get("skip_kind") != "rom"]
        kinds = ([f"known emulator issues: {', '.join(emulator)}"] if emulator else []) + \
                ([f"not for the ROM played (its pieces of other games): {', '.join(rom)}"] if rom else [])
        line += f" ({len(skipped)} skipped, {'; '.join(kinds)})"
    again = reproduce(report) if report["result"] in ("fail", "error", "running") else None
    if again:
        tail = f" (reproduce: {again})"
        return line[:900 - len(tail)] + tail
    return line[:900]


def kb(v):
    return "-" if v is None else f"{v / 1024:.1f}"


def summary_md(report):
    title = {"pass": "PASS", "fail": "FAILED", "not run": "COULDN'T RUN", "running": "STOPPED MID-RUN",
             "error": "THE HARNESS BROKE"}.get(report["result"], report["result"])
    lines = [f"## Play test ({report['route']}): {title}", ""]
    if report.get("failure"):
        f = report["failure"]
        lines += [f"**{f['kind']}** at step *{f['step']}*: {f['message']}", ""]
        again = reproduce(report)
        if again:
            lines += [f"Reproduce it, frame for frame: `{again}`", ""]
    emu = report.get("emulator", {})
    if emu.get("jitter") is False:
        seeded = "; the core's interrupt jitter off"
    elif emu.get("seed") is not None:
        seeded = f"; the core's interrupt jitter seeded {emu['seed']}"
    else:
        seeded = ""
    if emu.get("cpu") not in (None, "dynarec"):
        seeded += f"; the {emu['cpu']} interpreter, not the recompiler"
    deferred = ""
    if emu.get("deferred") is not None:
        deferred = (f" Read only once a frame's update is finished: {emu['deferred']} reads deferred, the game inside "
                    f"its frame's update (at most {emu.get('deferred_run_max', 0)} in a row); "
                    f"{emu.get('read_mid_draw', 0)} read while its picture was still being drawn.")
    lines += [f"{emu.get('frames', 0)} frames in {emu.get('seconds', 0)} s "
              f"({emu.get('frames_per_second', 0)} a second{seeded}); numbers only, nothing of the game's pictures." +
              deferred, ""]
    if report.get("screen_lag"):
        lags = ", ".join(f"{w.get('lag')} (black {w.get('dark_after')} after)" for w in report["screen_lag"])
        lines += [f"The rendered pass's picture against the game, frames behind over each warp's fade: {lags}.", ""]
    lines += ["| Step | Result | Frames | Notes |", "|---|---|---|---|"]
    for s in report["steps"]:
        notes = "; ".join(f"{k}: {v}" for k, v in (s.get("notes") or {}).items())
        if s.get("skipped"):
            why = "not for the ROM played" if s.get("skip_kind") == "rom" else "a known emulator issue"
            notes = (notes + "; " if notes else "") + f"skipped ({why}): {s['skipped']}"
        if s.get("failure"):
            notes = (notes + "; " if notes else "") + s["failure"]["message"]
        tight = s.get("tightest")
        if s.get("result") == "pass" and tight and tight["used"] * 2 > tight["allowed"]:
            notes = (notes + "; " if notes else "") + (f"tight: {tight['what']} used {tight['used']} of its "
                                                       f"{tight['allowed']} frames")
        lines.append(f"| {s['name']} | {s['result']} | {s['frames']} | {notes.replace('|', '/')} |")
    if report["checkpoints"]:
        lines += ["", "| Place | Scene | Room | Actors' heap free / largest block (KB) | Objects free (KB) | Actors "
                  "| Sound since the last (rms / peak) |", "|---|---|---|---|---|---|---|"]
        for c in report["checkpoints"]:
            a = c.get("arena") or {}
            o = c.get("objects") or {}
            scene = "-" if c.get("scene") is None else f"0x{c['scene']:02X}"
            sound = f"{c['sound']['rms']} / {c['sound']['peak']}" if c.get("sound") else "-"
            lines.append(f"| {c['name']} | {scene} | {c.get('room')} | {kb(a.get('free'))} / {kb(a.get('largest'))} "
                         f"| {kb(o.get('free'))} | {c.get('actors', '-')} | {sound} |")
    mem = report.get("memory", {})
    if mem.get("arena_free_min") is not None:
        lines += ["", f"Lowest on the route: the actors' heap {kb(mem['arena_free_min'])} KB free "
                      f"({mem.get('arena_free_min_at')}), its largest block {kb(mem['arena_largest_min'])} KB, objects "
                      f"{kb(mem.get('objects_free_min'))} KB free, {mem.get('actors_max')} actors at most."]
    if mem.get("audio_misc_free_min") is not None:
        lines += ["", f"The audio heap: its misc pool {mem['audio_misc_free_min']} bytes free at least (its sample DMA "
                      f"buffers take its end: {mem.get('audio_sample_dmas_min')} of {4 * (mem.get('audio_notes') or 0)} "
                      f"at least), the permanent pool {mem.get('audio_permanent_free_min')} bytes free, the mod's "
                      f"soundfont {'loaded' if mem.get('audio_mod_font') else 'not there'}, the body's voice font "
                      f"{'loaded' if mem.get('audio_body_font') else 'not there'}."]
        by_spec = mem.get("audio_by_spec") or {}
        if by_spec:
            lines += ["", "By audio spec (gAudioSpecs' row; 0 to 9 are one): " + "; ".join(
                f"spec {spec}: misc pool {row.get('misc_free_min')} bytes free, {row.get('sample_dmas_min')} DMA buffers, "
                f"{row.get('notes')} notes" for spec, row in sorted(by_spec.items(), key=lambda kv: int(kv[0]))) + "."]
    lines += memory_md(mem)
    lines += sweep_md(mem)
    return "\n".join(lines) + "\n"


def memory_md(mem):
    """The memory route's moments and the headroom they leave (tools/mod_memory.py: the margin, the budgets)"""
    lines = []
    scenarios = mem.get("scenarios") or []
    if scenarios:
        lines += ["", "| Moment (the memory route) | Scene | Largest free block, lowest (KB) | Free, lowest (KB) | "
                      "Objects free (KB) | Actors | The largest overlays loaded then |",
                  "|---|---|---|---|---|---|---|"]
        for s in scenarios:
            low = s.get("lowest") or {}
            overlays = ", ".join(f"{name} {kb(size)}" for name, size in low.get("largest_overlays", []))
            scene = "-" if s.get("scene") is None else f"0x{s['scene']:02X}"
            lines.append(f"| {s['name']} | {scene} | {kb(s.get('arena_largest_min'))} | {kb(s.get('arena_free_min'))} "
                         f"| {kb(s.get('objects_free_min'))} | {s.get('actors_max')} | {overlays or '-'} |")
    lines += limits_md(mem)
    if mem.get("arena_largest_min") is not None:
        room = mem["arena_largest_min"] - mod_memory.MARGIN
        lines += ["", f"Headroom: the actors' heap's largest free block went down to {kb(mem['arena_largest_min'])} KB "
                      f"({mem.get('arena_largest_min_at')}): {kb(room)} KB above the margin of "
                      f"{kb(mod_memory.MARGIN)} KB that it keeps (tools/mod_memory.py). That's what the code segment "
                      "may still grow by, and what MEASURED records (mod_memory.py --measured)."]
    return lines


def fill(mem, row, name):
    """A display list's highest fill in `row` (the route's memory, or a moment's) as a percentage of its size"""
    used, size = row.get(f"gfx_{name}_used_max"), mem.get(f"gfx_{name}_size")
    return "-" if used is None or not size else f"{100.0 * used / size:.1f}%"


def limits_md(mem):
    """The engine's fixed lists at their fullest (engine-limits-high-water): a line a moment of the memory route, then
    the route's highs, against mod_memory.CEILINGS"""
    if mem.get("gfx_reads") is None:
        return []
    lines = []
    cap = (L["CollisionCheckContext.colAT.count"], L["CollisionCheckContext.colAC.count"],
           L["CollisionCheckContext.colOC.count"])

    def cols(row):
        return " / ".join("-" if row.get(k) is None else str(row[k])
                          for k in ("colliders_at_max", "colliders_ac_max", "colliders_oc_max"))

    def dyna(row):
        return " / ".join("-" if row.get(f"dyna_{k}_max") is None else str(row[f"dyna_{k}_max"])
                          for k in ("slots", "polys", "verts"))
    scenarios = [s for s in mem.get("scenarios") or [] if s.get("gfx_polyOpa_used_max") is not None]
    if scenarios:
        lines += ["", "| Moment: the engine's lists at their fullest | polyOpa | polyXlu | overlay | Colliders AT / AC / "
                      "OC | Soft sprites | Solid slots / polygons / vertices |", "|---|---|---|---|---|---|---|"]
        for s in scenarios:
            lines.append(f"| {s['name']} | {fill(mem, s, 'polyOpa')} | {fill(mem, s, 'polyXlu')} | "
                         f"{fill(mem, s, 'overlay')} | {cols(s)} | {s.get('effects_max', '-')} | {dyna(s)} |")
    full = ", ".join(f"{name} {fill(mem, mem, name)} ({mem.get(f'gfx_{name}_used_max')} of "
                     f"{mem.get(f'gfx_{name}_size')} bytes, {mem.get(f'gfx_{name}_used_max_at')})"
                     for name in mm.GFX_LISTS if mem.get(f"gfx_{name}_used_max") is not None)
    lines += ["", f"The engine's lists at their fullest on the route (a frame's end; {mem.get('gfx_reads_skipped', 0)} "
                  f"of {mem['gfx_reads']} reads skipped, the frame's picture still being drawn): {full or 'none read'}. "
                  f"Colliders {cols(mem)} of {cap[0]} / {cap[1]} / {cap[2]}; soft sprites "
                  f"{mem.get('effects_max', '-')} of {mem.get('effects_size', '-')}" +
                  (" (the table full: more effects there replace others)"
                   if mem.get("effects_max") is not None and mem.get("effects_max") == mem.get("effects_size") else "") +
                  f" ({mem.get('effects_max_at', '-')}); the solid budget {dyna(mem)} of {L['BG_ACTOR_MAX']} / "
                  f"{mem.get('dyna_polys_list', '-')} / {mem.get('dyna_verts_list', '-')} "
                  f"({mem.get('dyna_polys_max_at', '-')}). Ceilings (tools/mod_memory.py CEILINGS): " +
                  ", ".join(f"{k} {v}" for k, v in mod_memory.CEILINGS.items()) + "."]
    return lines


def sweep_md(mem):
    """The sweep's rows (sweep-route): the SWEEP_TIGHTEST tightest by largest free block, then what wasn't reached"""
    rows = mem.get("sweep") or []
    if not rows:
        return []
    reached = sorted((w for w in rows if w.get("reached") and w.get("arena_largest_min") is not None),
                     key=lambda w: w["arena_largest_min"])
    lines = ["", f"The sweep: {len(reached)} of {len(rows)} arrivals measured; the {min(SWEEP_TIGHTEST, len(reached))} "
                 "tightest by largest free block (playtest.json's memory.sweep has them all).", "",
             "| Scene | Entrance scene | Clock | Layer | Room | Largest free block (KB) | Free (KB) | Objects free (KB) | "
             "Slots | Actors | Overlays | polyOpa | polyXlu | Colliders AT / AC / OC | Soft sprites | Solid slots / "
             "polygons / vertices |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for w in reached[:SWEEP_TIGHTEST]:
        cols = " / ".join(str(w.get(k, "-")) for k in ("colliders_at_max", "colliders_ac_max", "colliders_oc_max"))
        dyna = " / ".join(str(w.get(f"dyna_{k}_max", "-")) for k in ("slots", "polys", "verts")) + \
            f" of {L['BG_ACTOR_MAX']} / {w.get('dyna_polys_list', '-')} / {w.get('dyna_verts_list', '-')}"
        lines.append(f"| {w['scene']} | {w['entrance_scene']} | {w['clock']} | {w.get('layer')} | {w.get('room')} | "
                     f"{kb(w['arena_largest_min'])} | {kb(w.get('arena_free_min'))} | {kb(w.get('objects_free_min'))} | "
                     f"{w.get('object_slots')} | {w.get('actors_max')} | {w.get('overlays_loaded', '-')} | "
                     f"{fill(mem, w, 'polyOpa')} | {fill(mem, w, 'polyXlu')} | {cols} | {w.get('effects_max', '-')} | "
                     f"{dyna} |")
    missed = [w for w in rows if not w.get("reached")]
    if missed:
        lines += ["", "Not reached: " + "; ".join(f"{w['scene']} ({w['entrance_scene']}, {w['clock']}): "
                                                   f"{w.get('why', '?').split(' (')[0]}" for w in missed) + "."]
    left = [w for w in reached if w.get("left")]
    if left:
        lines += ["", "Left before the window's end: " + "; ".join(
            f"{w['scene']} ({w['clock']}) at frame {w['left']['frame']}" for w in left) + "."]
    return lines
