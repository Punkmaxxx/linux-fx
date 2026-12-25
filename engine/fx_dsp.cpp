/*
 * FxSound Linux DSP engine wrapper (AGPL-3.0-or-later).
 *
 * Wraps the vendored FxSound DfxDsp engine (dsp/ from fxsound-app) with a
 * small C API.  Mirrors what DfxDspPrivate + FxController do in the
 * Windows app: initialize with 10 EQ bands, push effect/knob/button values,
 * push EQ band frequency/boost, and process 32-bit float stereo buffers.
 */
#include "fx_dsp.h"

#include "codedefs.h"
#include "pt_defs.h"
#include "dfxp.h"
#include "DfxSdk.h"
#include "GraphicEq.h"
#include "slout.h"

#include <cstdio>
#include <cstring>
#include <cmath>

/* Referenced by dfxp_EqInit inside the engine; the Windows build defines
 * this in DfxDspEq.cpp (31 there, then the GUI switches to 10). */
int DFXP_GRAPHIC_EQ_NUM_BANDS = 10;

class QuietSlout : public CSlout {
public:
    int Display(int, char *) override { return OKAY; }
    int Error(int, char *) override { return OKAY; }
};

struct FxDspImpl {
    PT_HANDLE *dfxp = nullptr;
    PT_HANDLE *eq = nullptr;
    QuietSlout slout;
    int sample_rate = 48000;
    int channels = 2;
    int bypass = 0;
    float effect[FX_EFFECT_COUNT] = {0, 0, 0, 0, 0};
    int bands = 0;
};

static const int kEffectButton[FX_EFFECT_COUNT] = {
    DFX_UI_BUTTON_FIDELITY, DFX_UI_BUTTON_AMBIENCE, DFX_UI_BUTTON_SURROUND,
    DFX_UI_BUTTON_DYNAMIC_BOOST, DFX_UI_BUTTON_BASS_BOOST
};
static const int kEffectKnob[FX_EFFECT_COUNT] = {
    DFX_UI_KNOB_FIDELITY, DFX_UI_KNOB_AMBIENCE, DFX_UI_KNOB_SURROUND,
    DFX_UI_KNOB_DYNAMIC_BOOST, DFX_UI_KNOB_BASS_BOOST
};

extern "C" {

FxDsp *fxdsp_create(int sample_rate, int channels)
{
    if (channels < 1 || channels > 2) channels = 2;
    FxDsp *e = new FxDspImpl();
    e->sample_rate = sample_rate;
    e->channels = channels;

    DFXP_GRAPHIC_EQ_NUM_BANDS = 10;
    int rc = dfxpInit(&e->dfxp, (wchar_t *)L"DFX", 23, 14, 1, IS_FALSE, IS_FALSE, 0,
                      IS_FALSE, IS_FALSE, IS_FALSE, &e->slout);
    if (rc != OKAY || !e->dfxp) {
        delete e;
        return nullptr;
    }
    dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_VOCAL_REDUCTION_ON, IS_FALSE);

    rc = dfxpUniversalSetSignalFormat(e->dfxp, 32, channels, sample_rate, 32);
    if (rc != OKAY) {
        dfxpQuit(&e->dfxp);
        delete e;
        return nullptr;
    }
    dfxpEqGetGraphicEqHdl(e->dfxp, &e->eq);
    GraphicEqGetNumBands(e->eq, &e->bands);

    /* Defaults from FxController */
    fxdsp_set_filter_q(e, 1.0f);
    fxdsp_set_master_gain(e, 0.0f);
    fxdsp_set_balance(e, 0.0f);
    fxdsp_set_volume_leveling(e, 0.0f);
    /* music mode 2 (default) */
    dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_MUSIC_MODE, 2);
    dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_BYPASS, 0);
    e->bypass = 0;
    return e;
}

void fxdsp_destroy(FxDsp *e)
{
    if (!e) return;
    if (e->dfxp) dfxpQuit(&e->dfxp);
    delete e;
}

int fxdsp_process(FxDsp *e, const float *in, float *out, int frames)
{
    if (!e || !e->dfxp) return -1;
    if (frames <= 0) return 0;
    if (!out) out = (float *)in;
    /* dfxpUniversalModifySamples expects short* but with bps=32 treats the
     * buffer as float32; it copies in -> out then processes in place. */
    return dfxpUniversalModifySamples(e->dfxp, (short *)in, (short *)out, frames, IS_FALSE);
}

void fxdsp_set_bypass(FxDsp *e, int bypass)
{
    if (!e || !e->dfxp) return;
    e->bypass = bypass ? 1 : 0;
    dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_BYPASS, e->bypass);
}

int fxdsp_get_bypass(FxDsp *e) { return e ? e->bypass : 1; }

void fxdsp_set_effect(FxDsp *e, int effect, float value01)
{
    if (!e || !e->dfxp || effect < 0 || effect >= FX_EFFECT_COUNT) return;
    if (value01 < 0.0f) value01 = 0.0f;
    if (value01 > 1.0f) value01 = 1.0f;
    e->effect[effect] = value01;
    dfxpSetButtonValue(e->dfxp, kEffectButton[effect], value01 != 0.0f ? 1 : 0);
    dfxpSetKnobValue(e->dfxp, kEffectKnob[effect], (realtype)value01, false);
}

float fxdsp_get_effect(FxDsp *e, int effect)
{
    if (!e || effect < 0 || effect >= FX_EFFECT_COUNT) return 0.0f;
    return e->effect[effect];
}

void fxdsp_set_eq_band(FxDsp *e, int band, float freq_hz, float gain_db)
{
    if (!e || !e->dfxp || !e->eq) return;
    if (band < 0 || band >= e->bands) return;
    if (gain_db < -12.0f) gain_db = -12.0f;
    if (gain_db > 12.0f) gain_db = 12.0f;
    if (freq_hz < 20.0f) freq_hz = 20.0f;
    if (freq_hz > 20000.0f) freq_hz = 20000.0f;
    GraphicEqSetBandFreq(e->eq, band + 1, (realtype)freq_hz);
    dfxpEqSetBandBoostCut(e->dfxp, DFXP_STORAGE_TYPE_MEMORY, band + 1, (realtype)gain_db);
}

void fxdsp_set_eq_freq(FxDsp *e, int band, float freq_hz)
{
    if (!e || !e->eq || band < 0 || band >= e->bands) return;
    GraphicEqSetBandFreq(e->eq, band + 1, (realtype)freq_hz);
}

void fxdsp_set_eq_gain(FxDsp *e, int band, float gain_db)
{
    if (!e || !e->dfxp || band < 0 || band >= e->bands) return;
    dfxpEqSetBandBoostCut(e->dfxp, DFXP_STORAGE_TYPE_MEMORY, band + 1, (realtype)gain_db);
}

float fxdsp_get_eq_freq(FxDsp *e, int band)
{
    realtype f = 0;
    if (!e || !e->dfxp || band < 0 || band >= e->bands) return 0;
    dfxpEqGetBandCenterFrequency(e->dfxp, band + 1, &f);
    return (float)f;
}

float fxdsp_get_eq_gain(FxDsp *e, int band)
{
    realtype g = 0;
    if (!e || !e->eq || band < 0 || band >= e->bands) return 0;
    GraphicEqGetBandBoostCut(e->eq, band + 1, &g);
    return (float)g;
}

void fxdsp_set_eq_on(FxDsp *e, int on)
{
    if (!e || !e->dfxp) return;
    dfxpEqSetProcessingOn(e->dfxp, DFXP_STORAGE_TYPE_MEMORY, on ? 1 : 0);
}

int fxdsp_get_eq_on(FxDsp *e)
{
    int on = 0;
    if (!e || !e->dfxp) return 0;
    dfxpEqGetProcessingOn(e->dfxp, DFXP_STORAGE_TYPE_MEMORY, &on);
    return on;
}

int fxdsp_get_num_bands(FxDsp *e) { return e ? e->bands : 0; }

int fxdsp_set_num_bands(FxDsp *e, int bands)
{
    if (!e || !e->eq) return -1;
    if (bands != 5 && bands != 10 && bands != 15 && bands != 20 && bands != 31) return -1;
    if (GraphicEqSetNumBands(e->eq, bands) != OKAY) return -1;
    GraphicEqGetNumBands(e->eq, &e->bands);
    return 0;
}

void fxdsp_set_master_gain(FxDsp *e, float db)
{
    if (e && e->eq) GraphicEqSetMasterGain(e->eq, (realtype)db);
}
float fxdsp_get_master_gain(FxDsp *e)
{
    realtype v = 0;
    if (e && e->eq) GraphicEqGetMasterGain(e->eq, &v);
    return (float)v;
}
void fxdsp_set_balance(FxDsp *e, float db)
{
    if (e && e->eq) GraphicEqSetBalance(e->eq, (realtype)db);
}
float fxdsp_get_balance(FxDsp *e)
{
    realtype v = 0;
    if (e && e->eq) GraphicEqGetBalance(e->eq, &v);
    return (float)v;
}
void fxdsp_set_filter_q(FxDsp *e, float q)
{
    if (e && e->eq) GraphicEqSetFilterQ(e->eq, (realtype)q);
}
float fxdsp_get_filter_q(FxDsp *e)
{
    realtype v = 1;
    if (e && e->eq) GraphicEqGetFilterQ(e->eq, &v);
    return (float)v;
}
void fxdsp_set_volume_leveling(FxDsp *e, float db)
{
    if (e && e->eq) GraphicEqSetVolumeLeveling(e->eq, (realtype)db);
}
void fxdsp_set_normalization(FxDsp *e, float db)
{
    if (e && e->eq) GraphicEqSetNormalization(e->eq, (realtype)db);
}
void fxdsp_set_music_mode(FxDsp *e, int mode)
{
    if (e && e->dfxp) dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_MUSIC_MODE, mode);
}
void fxdsp_set_headphone(FxDsp *e, int on)
{
    if (e && e->dfxp) dfxpSetButtonValue(e->dfxp, DFX_UI_BUTTON_HEADPHONE, on ? 1 : 0);
}

void fxdsp_get_spectrum(FxDsp *e, float *values, int n)
{
    if (!e || !e->dfxp || !values || n <= 0) return;
    dfxpSpectrumGetBandValues(e->dfxp, values, n);
}

int fxdsp_set_sample_rate(FxDsp *e, int sample_rate, int channels)
{
    if (!e || !e->dfxp) return -1;
    if (channels < 1) channels = 1;
    if (channels > 2) channels = 2;
    e->sample_rate = sample_rate;
    e->channels = channels;
    return dfxpUniversalSetSignalFormat(e->dfxp, 32, channels, sample_rate, 32) == OKAY ? 0 : -1;
}

} // extern "C"
