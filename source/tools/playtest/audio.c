/*
 * The play test's audio plugin for mupen64plus (tools/playtest/, docs/how-it-works.md, "The play test": measured,
 * unheard): nothing is played and nothing is written to disk. Each buffer the game hands the audio interface (the
 * high-level RSP has mixed it into RDRAM: AI_DRAM_ADDR, AI_LEN) is measured as it's handed over: the samples counted,
 * their sum of squares, their peak and their zero crossings since the harness last asked (harness_audio_stats), and the
 * last ~2 seconds kept as mono samples in a ring in memory (harness_audio_copy) for a step that listens for a tune.
 *
 * A buffer is 16-bit stereo, left then right, big-endian on the console; the core keeps RDRAM as host-endian 32-bit
 * words, so each word holds one frame: left in its high half, right in its low half. The rate is the video clock's
 * (NTSC, 48,681,812 Hz) over AI_DACRATE + 1, as the console's DAC has it.
 *
 * Built by scripts/playtest.sh against Ubuntu's libmupen64plus-dev headers, loaded by tools/playtest/emu.py.
 */
#define M64P_PLUGIN_PROTOTYPES 1
#include <stddef.h>
#include <string.h>
#include <mupen64plus/m64p_common.h>
#include <mupen64plus/m64p_plugin.h>
#include <mupen64plus/m64p_types.h>

#define VI_CLOCK_NTSC 48681812.0
#define RING_SAMPLES 65536 /* Mono samples kept: about 2 s at 32 kHz */
#define RDRAM_MASK 0xFFFFFC

static AUDIO_INFO sInfo;
static int sHave;
static int sRate;
/* Since the harness last asked: samples (frames), sum of squares (of the mono mix), peak (of either side), zero
   crossings (of the mono mix), buffers */
static double sCount;
static double sSquares;
static int sPeak;
static double sCrossings;
static double sBuffers;
static int sLast;
static short sRing[RING_SAMPLES];
static unsigned int sRingAt;    /* The next sample's index */
static unsigned int sRingTotal; /* Samples written, ever (to know how many are real) */

/* stats: [samples, sum of squares, peak, zero crossings, buffers, rate], then cleared (but the rate) */
EXPORT void CALL harness_audio_stats(double* out) {
    out[0] = sCount;
    out[1] = sSquares;
    out[2] = sPeak;
    out[3] = sCrossings;
    out[4] = sBuffers;
    out[5] = sRate;
    sCount = sSquares = sCrossings = sBuffers = 0;
    sPeak = 0;
}

/* The last n mono samples (at most RING_SAMPLES), oldest first, into dst; how many were copied */
EXPORT int CALL harness_audio_copy(short* dst, int n) {
    unsigned int have = sRingTotal < RING_SAMPLES ? sRingTotal : RING_SAMPLES;
    unsigned int i;
    unsigned int from;

    if (n < 0) {
        return 0;
    }
    if ((unsigned int)n > have) {
        n = (int)have;
    }
    from = (sRingAt + RING_SAMPLES - (unsigned int)n) % RING_SAMPLES;
    for (i = 0; i < (unsigned int)n; i++) {
        dst[i] = sRing[(from + i) % RING_SAMPLES];
    }
    return n;
}

/* The DAC's rate, samples a second (0 until the game sets it) */
EXPORT int CALL harness_audio_rate(void) {
    return sRate;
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
        *type = M64PLUGIN_AUDIO;
    }
    if (version != NULL) {
        *version = 0x010000;
    }
    if (api != NULL) {
        *api = 0x020000;
    }
    if (name != NULL) {
        *name = "play test audio";
    }
    if (caps != NULL) {
        *caps = 0;
    }
    return M64ERR_SUCCESS;
}

EXPORT int CALL InitiateAudio(AUDIO_INFO info) {
    sInfo = info;
    sHave = 1;
    return 1;
}

EXPORT void CALL AiDacrateChanged(int system) {
    if (sHave && sInfo.AI_DACRATE_REG != NULL) {
        sRate = (int)(VI_CLOCK_NTSC / (double)(*sInfo.AI_DACRATE_REG + 1) + 0.5);
    }
}

EXPORT void CALL AiLenChanged(void) {
    unsigned int addr;
    unsigned int len;
    unsigned int i;
    const unsigned int* words;

    if (!sHave) {
        return;
    }
    addr = *sInfo.AI_DRAM_ADDR_REG & RDRAM_MASK;
    len = *sInfo.AI_LEN_REG & 0x3FFF8;
    if (addr + len > 0x800000) {
        return;
    }
    words = (const unsigned int*)(sInfo.RDRAM + addr);
    for (i = 0; i < len / 4; i++) {
        int left = (short)(words[i] >> 16);
        int right = (short)(words[i] & 0xFFFF);
        int mono = (left + right) / 2;
        int a = left < 0 ? -left : left;
        int b = right < 0 ? -right : right;

        sSquares += (double)mono * mono;
        if (a > sPeak) {
            sPeak = a;
        }
        if (b > sPeak) {
            sPeak = b;
        }
        if ((mono < 0) != (sLast < 0)) {
            sCrossings += 1;
        }
        sLast = mono;
        sRing[sRingAt] = (short)mono;
        sRingAt = (sRingAt + 1) % RING_SAMPLES;
        sRingTotal++;
    }
    sCount += len / 4;
    sBuffers += 1;
}

EXPORT void CALL ProcessAList(void) {
}

EXPORT void CALL SetSpeedFactor(int percent) {
}

EXPORT void CALL VolumeUp(void) {
}

EXPORT void CALL VolumeDown(void) {
}

EXPORT int CALL VolumeGetLevel(void) {
    return 100;
}

EXPORT void CALL VolumeSetLevel(int level) {
}

EXPORT void CALL VolumeMute(void) {
}

EXPORT const char* CALL VolumeGetString(void) {
    return "measured, unheard";
}

EXPORT int CALL RomOpen(void) {
    return 1;
}

EXPORT void CALL RomClosed(void) {
}
