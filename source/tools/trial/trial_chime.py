"""The trial's chime when its puzzle is solved: three notes rising on the trial's bell, a voice."""
# The trial build's sound (tools/kit.py trial writes it over what new-sfx starts): NA_SE_MOD_TRIAL_CHIME in the system
# bank, on TRIAL_BELL, an instrument of the mod's own soundfont (the trial's, a struck bell made by seqkit). The trial's
# event plays it in place of the game's chime as its chest appears, and the play test sees it play from sequence 0's
# channel for it (tools/playtest/route.py, the floor switch step).


def sound(s):
    bell = s.layer(instrument="TRIAL_BELL")
    bell.note("C4", 14, 100)
    bell.note("E4", 14, 96)
    bell.note("G4", 14, 96)
    bell.note("C5", 72, 90)
    under = s.layer(instrument="TRIAL_BELL", pan=48)
    under.rest(14)
    under.note("G3", 100, 60)
