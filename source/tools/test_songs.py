#!/usr/bin/env python3
"""
tools/check_songs.py's rules without a ROM, on the mod's own songs and on stand-in lines and texts written here: a line
that is one of the Termina Field wall's songs of Ocarina of Time's only as itself (its title, on the ocarina; never
inside one); an untaught line (no teaching text) never taught by a call or a talk's line; its notes never spelled by a
message of the mod's (glyphs, codes) or the README (names, arrows, letters), and the same texts let through for a taught
or known line, or with only part of the notes; a wall song with no title failing loudly; and tools/kit.py new-song's
refusals of --untaught with --teacher or --known, which write nothing. Run by scripts/check.sh.

    test_songs.py <mod dir> <decomp dir>
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_songs  # noqa: E402

# Ocarina of Time's Prelude of Light as a line writes it, and its flag (a stand-in keep row)
PRELUDE, FLAG = "^>^><^", "MOD_PLACE_FLAG_SONG_TEST_PRELUDE"
# A message of the mod's, in mod_message_data.h's form, around `body`
MESSAGE = 'DEFINE_MESSAGE(0x3E77, 0x00, 0x00,\nMSG(\nHEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)\n{body}\n)\n)\n'


def check(what, ok):
    if not ok:
        print(f"test_songs: {what}")
        sys.exit(1)


def line(song="MOD_SONG_TEST_PRELUDE", title="Prelude of Light", notes=PRELUDE, instrument="MODSONG_OCARINA",
         learned=FLAG):
    return (f'MOD_SONG({song}, "{title}", "{notes}", {instrument}, {learned},\n'
            f'         MOD_FIGHT_ALLOWED, MOD_CAN_TRAVEL, MODSONG_WARP, ENTRANCE(SOUTH_CLOCK_TOWN, 0), NULL)\n')


def errors(mod, decomp, lines, taught=(), body="", readme="", sources=None):
    """check_songs' errors on the mod's own songs with `lines` added at the end (the mod's own line of the Prelude's
    notes, if it has one, taken out for them), a message file of one message (`body`), `readme` as the README and
    `sources` as src/ (none teaching)"""
    text = re.sub(r'MOD_SONG\(\s*\w+,\s*"[^"]*",\s*"' + re.escape(PRELUDE) + r'",[^)]*\)[^)]*\)\n', "",
                  (mod / "src/mod_songs.def").read_text())
    at = text.rindex("\n// clang-format on")
    with tempfile.TemporaryDirectory() as tmp:
        path, messages = Path(tmp) / "mod_songs.def", Path(tmp) / "mod_message_data.h"
        path.write_text(text[:at] + "\n\n" + "\n".join(lines) + text[at:])
        messages.write_text(MESSAGE.format(body=body) if body else "")
        return check_songs.check(mod, decomp, path, extra_places=[FLAG], taught=set(taught), messages=messages,
                                 readme=readme, sources=sources or {})[0]


def told(errs):
    return [e for e in errs if "spells its notes" in e]


def main():
    here = Path(__file__).resolve().parent
    mod = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent
    decomp = Path(sys.argv[2]) if len(sys.argv) > 2 else mod / "decomp"
    errs, _ = check_songs.check(mod, decomp)
    check(f"the mod's own songs pass ({errs})", errs == [])

    # The wall's songs of Ocarina of Time's: the Prelude as itself passes, under another title or on another
    # instrument it doesn't, and a line inside one is refused whatever its title
    errs = errors(mod, decomp, [line()])
    check(f"the Prelude of Light, as itself, on the ocarina passes ({errs})", errs == [])
    errs = errors(mod, decomp, [line(title="Light Song")])
    check(f"the wall's Prelude under another title is refused ({errs})",
          any("the Termina Field wall's Prelude" in e and '"Prelude of Light"' in e for e in errs))
    errs = errors(mod, decomp, [line(instrument="OCARINA_INSTRUMENT_DEKU_TRUMPET")])
    check(f"the wall's Prelude on another instrument is refused ({errs})",
          any("the Termina Field wall's Prelude" in e for e in errs))
    errs = errors(mod, decomp, [line(notes=PRELUDE[:5])])
    check(f"a line inside the wall's Prelude is refused, titled as it ({errs})",
          any("inside the Termina Field wall's Prelude" in e for e in errs))
    errs = errors(mod, decomp, [line(title="Sun's Song", notes=check_songs.game_songs(decomp)["OCARINA_SONG_SUNS"])])
    check(f"the wall's Sun's Song as itself is still the game's own song ({errs})",
          any("OCARINA_SONG_SUNS's" in e for e in errs))
    saved = dict(check_songs.OOT_WALL_TITLES)
    del check_songs.OOT_WALL_TITLES["Nocturne"]
    try:
        check_songs.game_songs(decomp)
        check("a wall song the table has no title for fails loudly", False)
    except SystemExit as e:
        check(f"a wall song the table has no title for names it ({e})", "Nocturne" in str(e))
    finally:
        check_songs.OOT_WALL_TITLES.clear()
        check_songs.OOT_WALL_TITLES.update(saved)

    # Untaught: never taught by a call or a talk's line; taught, both are its own
    teach = {"src/overlays/actors/ovl_X/z_x.c": "void F(PlayState* play) {\n    ModSong_Teach(play, "
                                                "MOD_SONG_TEST_PRELUDE);\n}\n"}
    talk = {"src/overlays/actors/ovl_X/z_x.c": "static ModTalkLine sTalk[] = {\n    /* 0 */ { MODTALK_TEACH, { "
                                               "MODTALK_DONE, 0, 0 },\n        0x3E00, MOD_SONG_TEST_PRELUDE, 0, 0, 0 "
                                               "},\n};\n"}
    for what, sources in (("a ModSong_Teach call", teach), ("a talk's MODTALK_TEACH line", talk)):
        errs = errors(mod, decomp, [line()], sources=sources)
        check(f"an untaught line taught by {what} is refused ({errs})",
              any("is untaught" in e and "ovl_X/z_x.c teaches it" in e for e in errs))
        errs = errors(mod, decomp, [line()], taught=["MOD_SONG_TEST_PRELUDE"], sources=sources)
        check(f"a taught line taught by {what} passes ({errs})", errs == [])

    # Never told, in a message: its glyphs, the game's codes for them with a colour and a new line between, its names
    # in words; not five of the six, nor a name drawn from the game's state between them
    for what, body in (("its glyphs", '"Play [C-Up] [C-Right] [C-Up] [C-Right] [C-Left] [C-Up]!"'),
                       ("its codes, a colour and a new line between", 'BTN_CUP BTN_CRIGHT COLOR_RED BTN_CUP\n'
                        'COLOR_DEFAULT "\\n" BTN_CRIGHT BTN_CLEFT BTN_CUP'),
                       ("its names", '"Up, right, up, right,\\nleft, then up."')):
        errs = errors(mod, decomp, [line()], body=body)
        check(f"a message spelling an untaught line's notes by {what} is refused ({errs})",
              any("message 0x3E77" in e for e in told(errs)))
        errs = errors(mod, decomp, [line()], taught=["MOD_SONG_TEST_PRELUDE"], body=body)
        check(f"a taught line's notes in a message by {what} pass ({errs})", errs == [])
    for what, body in (("five of the six", '"[C-Up] [C-Right] [C-Up] [C-Right] [C-Left]"'),
                       ("a name between them", '"[C-Up] [C-Right] [C-Up]" NAME "[C-Right] [C-Left] [C-Up]"'),
                       ("its name alone", '"The " COLOR_RED "Prelude of Light" COLOR_DEFAULT " takes you there."')):
        errs = errors(mod, decomp, [line()], body=body)
        check(f"a message with {what} passes ({errs})", errs == [])

    # Never told, in the README: its names in bold, arrows between, a line's letters, the arrows themselves; not its
    # name, and not for a line known from the start
    for what, readme in (("its names", "Play **C-Up, C-Right, C-Up, C-Right, C-Left, C-Up** to warp.\n"),
                         ("arrows between", "\nthe tune: Up → Right → Up → Right → Left → Up\n"),
                         ("a line's letters", "Its notes are `^>^><^`.\n"),
                         ("the arrows themselves", "It goes ▲ ► ▲ ► ◄ ▲.\n")):
        errs = errors(mod, decomp, [line()], readme=readme)
        check(f"the README spelling an untaught line's notes by {what} is refused ({errs})",
              any("README.md:" in e for e in told(errs)))
    errs = errors(mod, decomp, [line()], readme="- **The Prelude of Light** takes Link to the Temple of Time: nobody "
                                                "in Termina tells you its notes.\n")
    check(f"the README naming the song passes ({errs})", errs == [])
    errs = errors(mod, decomp, [line(learned="MODSONG_KNOWN")],
                  readme="Play **C-Up, C-Right, C-Up, C-Right, C-Left, C-Up** to warp.\n")
    check(f"a known line's notes in the README pass ({errs})", errs == [])

    # tools/kit.py new-song: --untaught refused with --teacher or --known, nothing written
    before = (mod / "src/mod_songs.def").read_text()
    for extra in (["--teacher", "En_Test_Teacher"], ["--known"]):
        run = subprocess.run([sys.executable, str(mod / "tools/kit.py"), "new-song", "TEST_PRELUDE", "--notes",
                              PRELUDE, "--does", "note", "--fight", "allowed", "--untaught", *extra, "--side", "pre",
                              "--decomp",
                              str(decomp)], capture_output=True, text=True)
        check(f"new-song --untaught {extra[0]} is refused ({run.returncode}: {run.stderr.strip()})",
              run.returncode != 0 and "--untaught with " + extra[0] in run.stderr)
    check("new-song's refusals wrote nothing", (mod / "src/mod_songs.def").read_text() == before)
    print("== check_songs: the wall's songs only as themselves, untaught lines never taught nor told (messages, the "
          "README), new-song --untaught's refusals")


if __name__ == "__main__":
    main()
