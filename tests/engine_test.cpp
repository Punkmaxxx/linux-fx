/*
 * Numeric verification of the ported FxSound DSP engine on Linux.
 * Synthetic tones only; no external deps.
 */
#include "../engine/fx_dsp.h"
#include <cmath>
#include <cstdio>
#include <vector>
#include <algorithm>

static const double PI = 3.14159265358979323846;

/* Goertzel amplitude of frequency f in stereo interleaved float buffer */
static double tone_amp(const std::vector<float> &buf, int frames, int ch, double f, double sr)
{
    double re = 0, im = 0;
    for (int i = 0; i < frames; i++) {
        double x = buf[(size_t)i * ch]; /* left channel */
        double ph = 2.0 * PI * f * i / sr;
        re += x * cos(ph);
        im += x * sin(ph);
    }
    return 2.0 * sqrt(re * re + im * im) / frames;
}

struct Measurement {
    double gain_db;
    double thd_db; /* harmonics 2..5 relative to fundamental, approximate */
};

static Measurement measure(FxDsp *e, double f, double amp, int sr = 48000, int warm = 24000)
{
    const int ch = 2;
    const int n = 32768;
    std::vector<float> in, out;
    in.resize((size_t)warm * ch);
    out.resize((size_t)warm * ch);
    /* warm up with 0.5 s */
    for (int i = 0; i < warm; i++) {
        float s = (float)(amp * sin(2 * PI * f * i / sr));
        in[2 * i] = in[2 * i + 1] = s;
    }
    fxdsp_process(e, in.data(), out.data(), warm);

    in.assign((size_t)n * ch, 0.0f);
    out.assign((size_t)n * ch, 0.0f);
    for (int i = 0; i < n; i++) {
        float s = (float)(amp * sin(2 * PI * f * (warm + i) / sr));
        in[2 * i] = in[2 * i + 1] = s;
    }
    fxdsp_process(e, in.data(), out.data(), n);
    for (int i = 0; i < n * ch; i++) {
        if (!std::isfinite(out[i])) { return { -999.0, -999.0 }; }
    }
    double a0 = amp;
    double a1 = tone_amp(out, n, ch, f, sr);
    double h2 = tone_amp(out, n, ch, 2 * f, sr);
    double h3 = tone_amp(out, n, ch, 3 * f, sr);
    double h4 = tone_amp(out, n, ch, 4 * f, sr);
    double h5 = tone_amp(out, n, ch, 5 * f, sr);
    double hh = sqrt(h2 * h2 + h3 * h3 + h4 * h4 + h5 * h5);
    Measurement m;
    m.gain_db = 20.0 * log10(std::max(a1, 1e-12) / a0);
    m.thd_db = 20.0 * log10(std::max(hh, 1e-12) / std::max(a1, 1e-12));
    return m;
}

static void reset_neutral(FxDsp *e)
{
    for (int k = 0; k < FX_EFFECT_COUNT; k++) fxdsp_set_effect(e, k, 0.0f);
    int nb = fxdsp_get_num_bands(e);
    for (int b = 0; b < nb; b++) fxdsp_set_eq_gain(e, b, 0.0f);
    fxdsp_set_eq_on(e, 1);
    fxdsp_set_master_gain(e, 0.0f);
    fxdsp_set_balance(e, 0.0f);
    fxdsp_set_volume_leveling(e, 0.0f);
    fxdsp_set_filter_q(e, 1.0f);
    fxdsp_set_headphone(e, 0);
    fxdsp_set_music_mode(e, 2);
}

static int failures = 0;
static void check(bool ok, const char *name, const char *detail = "")
{
    printf("%s %-42s %s\n", ok ? "PASS" : "FAIL", name, detail);
    if (!ok) failures++;
}

int main()
{
    const int sr = 48000;
    FxDsp *e = fxdsp_create(sr, 2);
    if (!e) { printf("engine create failed\n"); return 1; }

    int nb = fxdsp_get_num_bands(e);
    printf("bands=%d:", nb);
    for (int b = 0; b < nb; b++) printf(" %.0f", fxdsp_get_eq_freq(e, b));
    printf("\n");

    /* 1. bypass is bit-exact passthrough */
    {
        fxdsp_set_bypass(e, 1);
        std::vector<float> in(2048), out(2048);
        for (size_t i = 0; i < in.size(); i++) in[i] = out[i] = (float)sin(i * 0.01);
        fxdsp_process(e, in.data(), out.data(), 1024);
        bool same = true;
        for (size_t i = 0; i < in.size(); i++) if (in[i] != out[i]) { same = false; break; }
        check(same, "bypass is bit-exact passthrough");
        fxdsp_set_bypass(e, 0);
    }

    /* 2. neutral state: ~unity gain, low distortion */
    reset_neutral(e);
    {
        auto m1 = measure(e, 1000, 0.25);
        char d[128]; snprintf(d, sizeof d, "gain=%.2f dB thd=%.1f dB", m1.gain_db, m1.thd_db);
        check(fabs(m1.gain_db) < 1.0, "neutral @1kHz gain near 0 dB", d);
        check(m1.thd_db < -30.0, "neutral @1kHz clean (THD < -30 dB)", d);
    }

    /* 3. EQ band +6 dB at 1 kHz */
    reset_neutral(e);
    {
        int band = -1; double best = 1e9;
        for (int b = 0; b < nb; b++) {
            double f = fxdsp_get_eq_freq(e, b);
            if (fabs(log(f / 1000.0)) < best) { best = fabs(log(f / 1000.0)); band = b; }
        }
        fxdsp_set_eq_band(e, band, 1000.0f, 6.0f);
        auto m = measure(e, 1000, 0.25);
        char d[128]; snprintf(d, sizeof d, "band=%d gain=%.2f dB", band, m.gain_db);
        check(fabs(m.gain_db - 6.0) < 1.0, "EQ +6 dB band boosts 1kHz by ~6 dB", d);
        auto m2 = measure(e, 5000, 0.25);
        snprintf(d, sizeof d, "gain=%.2f dB", m2.gain_db);
        check(fabs(m2.gain_db) < 1.0, "EQ +6 dB band leaves 5kHz flat", d);
        fxdsp_set_eq_band(e, band, fxdsp_get_eq_freq(e, band), 0.0f);
    }

    /* 4. Bass effect boosts low end, not highs */
    reset_neutral(e);
    {
        auto m0 = measure(e, 80, 0.25);
        fxdsp_set_effect(e, FX_EFFECT_BASS, 1.0f);
        auto m1 = measure(e, 80, 0.25);
        auto mh = measure(e, 6000, 0.25);
        char d[128]; snprintf(d, sizeof d, "80Hz %.2f -> %.2f dB, 6kHz %.2f dB", m0.gain_db, m1.gain_db, mh.gain_db);
        check(m1.gain_db - m0.gain_db > 2.0, "bass effect boosts 80 Hz", d);
        fxdsp_set_effect(e, FX_EFFECT_BASS, 0.0f);
    }

    /* 5. Fidelity effect changes high end */
    reset_neutral(e);
    {
        auto m0 = measure(e, 6000, 0.25);
        fxdsp_set_effect(e, FX_EFFECT_FIDELITY, 0.8f);
        auto m1 = measure(e, 6000, 0.25);
        char d[128]; snprintf(d, sizeof d, "6kHz %.2f -> %.2f dB", m0.gain_db, m1.gain_db);
        check(fabs(m1.gain_db - m0.gain_db) > 0.5, "fidelity effect affects high frequencies", d);
        fxdsp_set_effect(e, FX_EFFECT_FIDELITY, 0.0f);
    }

    /* 6. Dynamic boost: lifts quiet material, limits loud material.
     * The Maximizer adapts its boost to recent input level (~6 s estimator),
     * so give the quiet measurement a long warm-up. */
    reset_neutral(e);
    {
        auto lo0 = measure(e, 1000, 0.05, 48000, 48000);
        fxdsp_set_effect(e, FX_EFFECT_DYNAMIC_BOOST, 0.9f);
        auto lo1 = measure(e, 1000, 0.05, 48000, 8 * 48000);
        auto hi1 = measure(e, 1000, 0.5, 48000, 48000);
        char d[128]; snprintf(d, sizeof d, "quiet %.2f->%.2f dB, loud %.2f dB", lo0.gain_db, lo1.gain_db, hi1.gain_db);
        check(lo1.gain_db - lo0.gain_db > 4.0, "dynamic boost lifts quiet signal", d);
        check(hi1.gain_db < lo1.gain_db, "dynamic boost limits louder signal", d);
        fxdsp_set_effect(e, FX_EFFECT_DYNAMIC_BOOST, 0.0f);
    }

    /* 7. Surround / ambience produce finite, non-passthrough stereo */
    reset_neutral(e);
    {
        fxdsp_set_effect(e, FX_EFFECT_SURROUND, 0.8f);
        auto m = measure(e, 1000, 0.25);
        char d[128]; snprintf(d, sizeof d, "gain=%.2f dB thd=%.1f dB", m.gain_db, m.thd_db);
        check(m.gain_db > -900 && std::isfinite(m.gain_db), "surround effect produces finite audio", d);
        fxdsp_set_effect(e, FX_EFFECT_SURROUND, 0.0f);
        fxdsp_set_effect(e, FX_EFFECT_AMBIENCE, 0.8f);
        auto m2 = measure(e, 1000, 0.25);
        snprintf(d, sizeof d, "gain=%.2f dB thd=%.1f dB", m2.gain_db, m2.thd_db);
        check(std::isfinite(m2.gain_db) && m2.gain_db > -900, "ambience effect produces finite audio", d);
        fxdsp_set_effect(e, FX_EFFECT_AMBIENCE, 0.0f);
    }

    /* 8. master gain */
    reset_neutral(e);
    {
        fxdsp_set_master_gain(e, -6.0f);
        auto m = measure(e, 1000, 0.25);
        char d[128]; snprintf(d, sizeof d, "gain=%.2f dB", m.gain_db);
        check(fabs(m.gain_db + 6.0) < 1.5, "master gain -6 dB attenuates ~6 dB", d);
        fxdsp_set_master_gain(e, 0.0f);
    }

    /* 9. presets: Default-like vs neutral should differ and stay finite */
    reset_neutral(e);
    {
        auto neut = measure(e, 100, 0.25);
        fxdsp_set_effect(e, FX_EFFECT_FIDELITY, 50 / 127.0f);
        fxdsp_set_effect(e, FX_EFFECT_SURROUND, 20 / 127.0f);
        fxdsp_set_effect(e, FX_EFFECT_DYNAMIC_BOOST, 60 / 127.0f);
        fxdsp_set_effect(e, FX_EFFECT_BASS, 60 / 127.0f);
        for (int b = 0; b < nb; b++) {
            static const float cf[10] = {62.5f, 115, 250, 450, 630, 1250, 2700, 5300, 7500, 13000};
            fxdsp_set_eq_band(e, b, cf[b], 0.0f);
        }
        auto dfx = measure(e, 100, 0.25);
        char d[128]; snprintf(d, sizeof d, "neutral %.2f dB -> default %.2f dB", neut.gain_db, dfx.gain_db);
        check(std::isfinite(dfx.gain_db) && fabs(dfx.gain_db - neut.gain_db) > 1.0, "default preset audibly changes output", d);
    }

    /* 10. sample format change (44.1k) */
    reset_neutral(e);
    {
        check(fxdsp_set_sample_rate(e, 44100, 2) == 0, "switch to 44.1 kHz");
        auto m = measure(e, 1000, 0.25, 44100);
        char d[128]; snprintf(d, sizeof d, "gain=%.2f dB thd=%.1f dB", m.gain_db, m.thd_db);
        check(fabs(m.gain_db) < 1.0, "neutral @44.1k gain near 0 dB", d);
    }

    fxdsp_destroy(e);
    printf("\n%s (%d failures)\n", failures ? "FAILED" : "ALL PASSED", failures);
    return failures ? 1 : 0;
}
