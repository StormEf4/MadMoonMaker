"""A flat blade made whole at a gossip stone or an owl statue: a rising chime."""
# NA_SE_MOD_BLADE_MEND: a sound effect of the mod's own, in the item bank.
# Its line is in src/mod_sfx.def and its sound here, written into sequence 0 by tools/gen_sfx.py (scripts/check.sh
# checks sequence 0 has it under the same id as C).
#
# Played by the blade registry (z_mod_blade.c) at the mender as a flat blade's blow makes it whole. The mod's own: a
# chime of clinks rising a fifth and an octave over a fairy's shimmer. About half a second. (Made by tools/kit.py
# new-sfx from tools/templates/sfx.py.in; written by tools/gen_sfx.py.)


def sound(s):
    # The chime: clinks rising
    chime = s.layer(instrument=26)
    chime.note("A4", 8, 96)
    chime.note("E5", 8, 100)
    chime.note("A5", 24, 104)
    # A fairy's shimmer under it
    shimmer = s.layer(instrument=69, pan=76)
    shimmer.rest(4)
    shimmer.note("C4", 36, 72)
