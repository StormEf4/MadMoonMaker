/*
 * The play test's video plugin for mupen64plus (tools/playtest/, docs/how-it-works.md, "The play test"): headless. It
 * draws nothing, but ends every display list the way a real renderer's full sync does, with the RDP's interrupt, which
 * the game's scheduler waits for before it starts the next frame (src/code/sched.c's RDP_DONE_MSG). With no video
 * plugin at all the core's stand-in never raises it, and the game stops at its first frame.
 *
 * Built by scripts/playtest.sh against Ubuntu's libmupen64plus-dev headers, loaded by tools/playtest/emu.py.
 */
#define M64P_PLUGIN_PROTOTYPES 1
#include <stddef.h>
#include <mupen64plus/m64p_common.h>
#include <mupen64plus/m64p_plugin.h>
#include <mupen64plus/m64p_types.h>

#define MI_INTR_DP 0x20

static GFX_INFO sInfo;
static unsigned int sDisplayLists;

/* How many display lists the game has handed over: the harness's own count of frames drawn */
EXPORT unsigned int CALL harness_display_lists(void) {
    return sDisplayLists;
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
        *type = M64PLUGIN_GFX;
    }
    if (version != NULL) {
        *version = 0x010000;
    }
    if (api != NULL) {
        *api = 0x020200;
    }
    if (name != NULL) {
        *name = "play test headless video";
    }
    if (caps != NULL) {
        *caps = 0;
    }
    return M64ERR_SUCCESS;
}

EXPORT int CALL InitiateGFX(GFX_INFO info) {
    sInfo = info;
    return 1;
}

/* A display list: nothing drawn, and the RDP done with it at once */
EXPORT void CALL ProcessDList(void) {
    sDisplayLists++;
    *sInfo.MI_INTR_REG |= MI_INTR_DP;
    sInfo.CheckInterrupts();
}

EXPORT void CALL ProcessRDPList(void) {
    *sInfo.MI_INTR_REG |= MI_INTR_DP;
    sInfo.CheckInterrupts();
}

EXPORT void CALL ChangeWindow(void) {
}

EXPORT void CALL MoveScreen(int x, int y) {
}

EXPORT int CALL RomOpen(void) {
    return 1;
}

EXPORT void CALL RomClosed(void) {
}

EXPORT void CALL ShowCFB(void) {
}

EXPORT void CALL UpdateScreen(void) {
}

EXPORT void CALL ViStatusChanged(void) {
}

EXPORT void CALL ViWidthChanged(void) {
}

/* No picture: a size of nothing */
EXPORT void CALL ReadScreen2(void* dest, int* width, int* height, int front) {
    *width = 0;
    *height = 0;
}

EXPORT void CALL SetRenderingCallback(void (*callback)(int)) {
}

EXPORT void CALL ResizeVideoOutput(int width, int height) {
}

EXPORT void CALL FBRead(unsigned int addr) {
}

EXPORT void CALL FBWrite(unsigned int addr, unsigned int size) {
}

EXPORT void CALL FBGetFrameBufferInfo(void* p) {
}
