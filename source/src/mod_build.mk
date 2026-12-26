# Mod: the mod's own build flags, their one home. The decomp's Makefile includes this file inside its IDO block (one
# line of the patch, `-include src/mod_build.mk`); scripts/check.sh's IDO compile (ido_cc) and tools/check_memory.py
# --static read MOD_CODE_IDO_OPT from here, and check.sh fails when the three disagree (docs/how-it-works.md, "Memory").
#
# The code segment's own files (src/code/z_mod_*.c) are compiled without loop unrolling: every byte of the code
# segment comes off the actors' heap in every scene, and IDO's uopt unrolls a loop into several copies of its body.
# Only size and speed change, never what the code means (the mod's loops are short walks of its tables). Only the code
# segment: an overlay's bytes are paid only while its actor lives
MOD_CODE_IDO_OPT := -Wo,-loopunroll,0

$(BUILD_DIR)/src/code/z_mod_%.o: OPTFLAGS += $(MOD_CODE_IDO_OPT)
