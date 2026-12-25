/*
 * Shared memory state between the FxSound Linux GUI/CLI and the audio
 * plugin running inside PipeWire (AGPL-3.0-or-later).
 *
 * Plain C layout, mirrored in Python with ctypes.  Writers use a seqlock
 * (odd seq = update in progress).
 */
#ifndef FX_SHM_H
#define FX_SHM_H

#include <stdint.h>

#define FX_SHM_MAGIC      0x4658534CU /* "FXSL" */
#define FX_SHM_VERSION    1u
#define FX_MAX_BANDS      31
#define FX_NUM_EFFECTS    5
#define FX_SPECTRUM_BANDS 10

typedef struct FxSharedState {
    uint32_t magic;
    uint32_t version;
    uint32_t seq; /* even = stable; writer sets odd while updating */

    /* --- parameters (GUI -> plugin) --- */
    int32_t bypass;                 /* 1 = power off / passthrough */
    float effects[FX_NUM_EFFECTS];  /* Fidelity, Ambience, Surround, DynamicBoost, Bass (0..1) */
    int32_t eq_on;                  /* 1 = graphic EQ active */
    int32_t num_bands;              /* 5,10,15,20,31; default 10 */
    float eq_freq[FX_MAX_BANDS];    /* Hz per band */
    float eq_gain[FX_MAX_BANDS];    /* dB per band (-12..12) */
    float master_gain;              /* dB */
    float balance;                  /* dB */
    float filter_q;                 /* 1..3 */
    float volume_leveling;          /* dB */
    float normalization;            /* dB */
    int32_t music_mode;             /* 1, 2, 3 */
    int32_t headphone;              /* 0/1 */
    uint32_t params_seq;            /* bumped by GUI for each change (debug) */

    /* --- feedback (plugin -> GUI) --- */
    uint32_t spectrum_seq;
    float spectrum[FX_SPECTRUM_BANDS];
    float peak_left;
    float peak_right;
    uint32_t processed_frames_low;
    uint32_t processed_frames_high;

    uint32_t reserved[8];
} FxSharedState;

#endif /* FX_SHM_H */
