/*
 * The play test's input plugin for mupen64plus (tools/playtest/, docs/how-it-works.md, "The play test"): controller 1
 * is a standard pad with no pak, whose buttons and stick are what the harness last set with harness_set(). The game
 * reads it through the PIF as it reads a real one (libultra's osContStartReadData), once a vertical blank.
 *
 * The value is the plugin API's BUTTONS word: the buttons' low byte first (bit 0 D-right ... bit 7 A), then C-right
 * ... L, then the stick's x and y (signed bytes). tools/playtest/emu.py turns the game's own button bits (BTN_A ...)
 * into it.
 *
 * The seed (harness_seed): the core times the PI and SI interrupts with a little jitter of libc's rand() ("Randomize
 * PI/SI Interrupt Timing", on by default), which it seeds from time() as a ROM starts, before it opens the plugins'
 * ROMs. So RomOpen here seeds it again with the run's own seed: the same seed plays the same run, frame for frame,
 * whatever the machine's speed (docs/how-it-works.md, "The play test": the seed).
 *
 * Built by scripts/playtest.sh against Ubuntu's libmupen64plus-dev headers, loaded by tools/playtest/emu.py.
 */
#define M64P_PLUGIN_PROTOTYPES 1
#include <stddef.h>
#include <stdlib.h>
#include <mupen64plus/m64p_common.h>
#include <mupen64plus/m64p_plugin.h>
#include <mupen64plus/m64p_types.h>

static unsigned int sButtons[4];
static unsigned int sReads;
static CONTROL* sControls;
static int sSeeded;
static unsigned int sSeed;

/* The seed the core's interrupt jitter is given as the ROM opens (before CMD_EXECUTE) */
EXPORT void CALL harness_seed(unsigned int seed) {
    sSeed = seed;
    sSeeded = 1;
}

/* What controller `ctl` holds from now on */
EXPORT void CALL harness_set(int ctl, unsigned int value) {
    sButtons[ctl & 3] = value;
}

/* How many times the game has read the pad */
EXPORT unsigned int CALL harness_reads(void) {
    return sReads;
}

EXPORT m64p_error CALL PluginStartup(m64p_dynlib_handle core, void* context,
                                     void (*debug)(void*, int, const char*)) {
    return M64ERR_SUCCESS;
}

EXPORT m64p_error CALL PluginShutdown(void) {
    return M64ERR_SUCCESS;
}

EXPORT m64p_error CALL PluginGetVersion(m64p_plugin_type* type, int* version, int* api, const char** name,
                                        int* caps) {
    if (type != NULL) {
        *type = M64PLUGIN_INPUT;
    }
    if (version != NULL) {
        *version = 0x010000;
    }
    if (api != NULL) {
        *api = 0x020100;
    }
    if (name != NULL) {
        *name = "play test input";
    }
    if (caps != NULL) {
        *caps = 0;
    }
    return M64ERR_SUCCESS;
}

EXPORT void CALL InitiateControllers(CONTROL_INFO info) {
    int i;

    sControls = info.Controls;
    for (i = 0; i < 4; i++) {
        sControls[i].Present = (i == 0);
        sControls[i].RawData = 0;
        sControls[i].Plugin = PLUGIN_NONE;
        sControls[i].Type = CONT_TYPE_STANDARD;
    }
}

EXPORT void CALL GetKeys(int ctl, BUTTONS* keys) {
    sReads++;
    keys->Value = sButtons[ctl & 3];
}

EXPORT void CALL ControllerCommand(int ctl, unsigned char* command) {
}

EXPORT void CALL ReadController(int ctl, unsigned char* command) {
}

EXPORT int CALL RomOpen(void) {
    /* (After the core's own srand(time(NULL)) in main_run, before the first instruction) */
    if (sSeeded) {
        srand(sSeed);
    }
    return 1;
}

EXPORT void CALL RomClosed(void) {
}

EXPORT void CALL SDL_KeyDown(int mod, int key) {
}

EXPORT void CALL SDL_KeyUp(int mod, int key) {
}

EXPORT void CALL RenderCallback(void) {
}
