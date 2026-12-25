/*
 * FxSound Linux DSP engine API - thin C wrapper around the ported FxSound
 * DfxDsp engine (AGPL-3.0-or-later).
 */
#ifndef FX_DSP_H
#define FX_DSP_H

#ifdef __cplusplus
extern "C" {
#endif

/* Effect ids, matching DfxDsp::Effect. */
enum {
    FX_EFFECT_FIDELITY = 0,
    FX_EFFECT_AMBIENCE = 1,
    FX_EFFECT_SURROUND = 2,
    FX_EFFECT_DYNAMIC_BOOST = 3,
    FX_EFFECT_BASS = 4,
    FX_EFFECT_COUNT = 5
};

typedef struct FxDspImpl FxDsp;

/* Create an engine for interleaved 32-bit float samples. */
FxDsp *fxdsp_create(int sample_rate, int channels);
void fxdsp_destroy(FxDsp *e);

/* Process `frames` interleaved sample sets (frames * channels floats).
 * in and out may alias (in-place is fine). Returns 0 on success. */
int fxdsp_process(FxDsp *e, const float *in, float *out, int frames);

/* Power / bypass: bypass=1 passes audio through untouched. */
void fxdsp_set_bypass(FxDsp *e, int bypass);
int fxdsp_get_bypass(FxDsp *e);

/* Effect slider value in 0..1 (FxSound UI shows 0..10, i.e. value*10).
 * A value of 0 also switches that effect off, like the Windows app. */
void fxdsp_set_effect(FxDsp *e, int effect, float value01);
float fxdsp_get_effect(FxDsp *e, int effect);

/* Graphic EQ: band is 0-based. freq_hz in Hz, gain_db in -12..+12. */
void fxdsp_set_eq_band(FxDsp *e, int band, float freq_hz, float gain_db);
void fxdsp_set_eq_freq(FxDsp *e, int band, float freq_hz);
void fxdsp_set_eq_gain(FxDsp *e, int band, float gain_db);
float fxdsp_get_eq_freq(FxDsp *e, int band);
float fxdsp_get_eq_gain(FxDsp *e, int band);
void fxdsp_set_eq_on(FxDsp *e, int on);
int fxdsp_get_eq_on(FxDsp *e);
int fxdsp_get_num_bands(FxDsp *e);
int fxdsp_set_num_bands(FxDsp *e, int bands);

/* Extra GraphicEq controls from the Pro view. */
void fxdsp_set_master_gain(FxDsp *e, float db);
float fxdsp_get_master_gain(FxDsp *e);
void fxdsp_set_balance(FxDsp *e, float db);
float fxdsp_get_balance(FxDsp *e);
void fxdsp_set_filter_q(FxDsp *e, float q);
float fxdsp_get_filter_q(FxDsp *e);
void fxdsp_set_volume_leveling(FxDsp *e, float db);
void fxdsp_set_normalization(FxDsp *e, float db);
void fxdsp_set_music_mode(FxDsp *e, int mode); /* 1, 2 (default) or 3 */
void fxdsp_set_headphone(FxDsp *e, int on);

/* Spectrum analyser values (0..1-ish), array of size n. */
void fxdsp_get_spectrum(FxDsp *e, float *values, int n);

/* Sample-rate change support (re-inits DSP format). */
int fxdsp_set_sample_rate(FxDsp *e, int sample_rate, int channels);

#ifdef __cplusplus
}
#endif

#endif /* FX_DSP_H */
