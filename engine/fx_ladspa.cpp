/*
 * FxSound Linux - LADSPA stereo processor plugin (AGPL-3.0-or-later)
 *
 * Loaded by PipeWire's filter-chain module to create the "FxSound Output"
 * virtual sink.  All live parameters come from a shared memory block
 * (see fx_shm.h) written by the GUI/CLI, so no LADSPA control ports are
 * needed and every slider takes effect on the next audio block.
 */
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <string>
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <cstddef>

#include "fx_dsp.h"
#include "fx_shm.h"

typedef float LADSPA_Data;
typedef void *LADSPA_Handle;

/* Minimal LADSPA 1.1 header subset (LGPL header, we only need declarations). */
typedef struct {
    unsigned long UniqueID;
    const char *Label;
    int Properties;
    const char *Name;
    const char *Maker;
    const char *Copyright;
    unsigned long PortCount;
    const int *PortDescriptors;
    const char *const *PortNames;
    const void *PortRangeHints;
    void *ImplementationData;
    LADSPA_Handle (*instantiate)(const void *Descriptor, unsigned long SampleRate);
    void (*connect_port)(LADSPA_Handle Instance, unsigned long Port, LADSPA_Data *Data);
    void (*activate)(LADSPA_Handle Instance);
    void (*run)(LADSPA_Handle Instance, unsigned long SampleCount);
    void (*run_adding)(LADSPA_Handle Instance, unsigned long SampleCount);
    void (*set_run_adding_gain)(LADSPA_Handle Instance, LADSPA_Data gain);
    void (*deactivate)(LADSPA_Handle Instance);
    void (*cleanup)(LADSPA_Handle Instance);
} LADSPA_Descriptor_stub;

/* LADSPA port descriptor bits */
#define LADSPA_PORT_INPUT   0x1
#define LADSPA_PORT_OUTPUT  0x2
#define LADSPA_PORT_CONTROL 0x4
#define LADSPA_PORT_AUDIO   0x8
#define LADSPA_PROPERTY_HARD_RT_CAPABLE 0x1

struct PluginInstance {
    FxDsp *engine = nullptr;
    unsigned long sample_rate = 48000;

    LADSPA_Data *in_l = nullptr;
    LADSPA_Data *in_r = nullptr;
    LADSPA_Data *out_l = nullptr;
    LADSPA_Data *out_r = nullptr;

    void *shm = nullptr;
    size_t shm_size = 0;
    FxSharedState state{};        /* last applied state */
    int have_state = 0;
    int shm_checked = 0;

    /* temp interleaved buffers */
    float *buf_in = nullptr;
    float *buf_out = nullptr;
    int buf_frames = 0;

    /* meter/spectrum accumulation */
    uint64_t frames_total = 0;
    uint32_t frames_since_spec = 0;
    float peak_l = 0, peak_r = 0;
    int spec_ticks = 0;
};

static std::string shm_path()
{
    const char *env = getenv("FXSOUND_SHM");
    if (env && *env) return std::string(env);
    const char *xdg = getenv("XDG_RUNTIME_DIR");
    char buf[512];
    if (xdg && *xdg) {
        snprintf(buf, sizeof buf, "%s/fxsound-linux", xdg);
    } else {
        snprintf(buf, sizeof buf, "/tmp/fxsound-linux-%u", (unsigned)getuid());
    }
    mkdir(buf, 0700);
    return std::string(buf) + "/state.shm";
}

static void try_map_shm(PluginInstance *p)
{
    if (p->shm) return;
    std::string path = shm_path();
    int fd = open(path.c_str(), O_RDWR);
    if (fd < 0) return;
    if (ftruncate(fd, (off_t)sizeof(FxSharedState)) != 0) {
        /* file may already be right size; ignore failure if size ok */
    }
    void *m = mmap(nullptr, sizeof(FxSharedState), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (m == MAP_FAILED) return;
    p->shm = m;
    p->shm_size = sizeof(FxSharedState);
}

static inline void cpu_relax()
{
#if defined(__x86_64__) || defined(__i386__)
    __builtin_ia32_pause();
#endif
}

/* Copy shared state with a seqlock-style retry. Returns 1 if valid. */
static int read_shm_state(PluginInstance *p, FxSharedState *out)
{
    if (!p->shm) {
        if (!p->shm_checked || (p->spec_ticks & 63) == 0) {
            p->shm_checked = 1;
            try_map_shm(p);
        }
        if (!p->shm) return 0;
    }
    volatile FxSharedState *s = (volatile FxSharedState *)p->shm;
    if (s->magic != FX_SHM_MAGIC || s->version != FX_SHM_VERSION) return 0;
    for (int tries = 0; tries < 4; tries++) {
        uint32_t seq0 = s->seq;
        if (seq0 & 1u) { cpu_relax(); continue; }
        memcpy(out, p->shm, sizeof(FxSharedState));
        if (s->seq == seq0) return 1;
        cpu_relax();
    }
    return 0;
}

static void apply_state(PluginInstance *p, const FxSharedState &st)
{
    FxSharedState &prev = p->state;
    FxDsp *e = p->engine;

    if (!p->have_state || prev.bypass != st.bypass) fxdsp_set_bypass(e, st.bypass);
    for (int i = 0; i < FX_NUM_EFFECTS; i++)
        if (!p->have_state || prev.effects[i] != st.effects[i]) fxdsp_set_effect(e, i, st.effects[i]);

    int nb = st.num_bands;
    if (nb < 1 || nb > FX_MAX_BANDS) nb = 10;
    if (!p->have_state || prev.num_bands != nb) fxdsp_set_num_bands(e, nb);
    if (!p->have_state || prev.eq_on != st.eq_on) fxdsp_set_eq_on(e, st.eq_on);

    for (int b = 0; b < nb; b++) {
        bool first = !p->have_state || prev.num_bands != st.num_bands;
        if (first || prev.eq_freq[b] != st.eq_freq[b] || prev.eq_gain[b] != st.eq_gain[b]) {
            fxdsp_set_eq_band(e, b, st.eq_freq[b], st.eq_gain[b]);
        }
    }
    if (!p->have_state || prev.master_gain != st.master_gain) fxdsp_set_master_gain(e, st.master_gain);
    if (!p->have_state || prev.balance != st.balance) fxdsp_set_balance(e, st.balance);
    if (!p->have_state || prev.filter_q != st.filter_q) fxdsp_set_filter_q(e, st.filter_q);
    if (!p->have_state || prev.volume_leveling != st.volume_leveling) fxdsp_set_volume_leveling(e, st.volume_leveling);
    if (!p->have_state || prev.normalization != st.normalization) fxdsp_set_normalization(e, st.normalization);
    if (!p->have_state || prev.music_mode != st.music_mode) fxdsp_set_music_mode(e, st.music_mode);
    if (!p->have_state || prev.headphone != st.headphone) fxdsp_set_headphone(e, st.headphone);

    prev = st;
    p->have_state = 1;
}

/* ---- LADSPA entry points ---- */

static LADSPA_Handle ladspa_instantiate(const void *, unsigned long SampleRate)
{
    PluginInstance *p = new PluginInstance();
    p->sample_rate = SampleRate ? SampleRate : 48000;
    p->engine = fxdsp_create((int)p->sample_rate, 2);
    if (!p->engine) {
        fprintf(stderr, "fxsound-ladspa: failed to create DSP engine\n");
    }
    return (LADSPA_Handle)p;
}

static void ladspa_connect_port(LADSPA_Handle h, unsigned long port, LADSPA_Data *data)
{
    PluginInstance *p = (PluginInstance *)h;
    if (!p) return;
    switch (port) {
    case 0: p->in_l = data; break;
    case 1: p->in_r = data; break;
    case 2: p->out_l = data; break;
    case 3: p->out_r = data; break;
    default: break;
    }
}

static void ladspa_activate(LADSPA_Handle) {}

static void ladspa_run(LADSPA_Handle h, unsigned long n)
{
    PluginInstance *p = (PluginInstance *)h;
    if (!p) return;
    if (!p->in_l || !p->in_r || !p->out_l || !p->out_r) return;

    /* read live settings */
    FxSharedState st;
    if (read_shm_state(p, &st) && p->engine) {
        bool changed = !p->have_state;
        if (!changed) {
            /* cheap check on the whole struct (seq already consistent) */
            if (memcmp(&st, &p->state, offsetof(FxSharedState, spectrum_seq)) != 0) changed = true;
        }
        /* Ignore feedback fields in change detection by masking via apply_state's diffs. */
        if (changed) apply_state(p, st);
    }

    if (!p->engine || !p->have_state) {
        /* No DSP or no GUI state available yet: bit-exact passthrough. */
        memcpy(p->out_l, p->in_l, n * sizeof(float));
        memcpy(p->out_r, p->in_r, n * sizeof(float));
        p->frames_total += n;
        p->frames_since_spec += (uint32_t)n;
        p->spec_ticks++;
        return;
    }

    static const int kBlock = 1024;
    if (p->buf_frames < kBlock) {
        free(p->buf_in); free(p->buf_out);
        p->buf_frames = kBlock;
        p->buf_in = (float *)malloc(sizeof(float) * 2 * kBlock);
        p->buf_out = (float *)malloc(sizeof(float) * 2 * kBlock);
    }

    float pl = p->peak_l, pr = p->peak_r;
    unsigned long off = 0;
    while (off < n) {
        int chunk = (int)((n - off) > (unsigned long)kBlock ? (unsigned long)kBlock : (n - off));
        for (int i = 0; i < chunk; i++) {
            p->buf_in[2 * i] = p->in_l[off + i];
            p->buf_in[2 * i + 1] = p->in_r[off + i];
        }
        fxdsp_process(p->engine, p->buf_in, p->buf_out, chunk);
        for (int i = 0; i < chunk; i++) {
            float l = p->buf_out[2 * i];
            float r = p->buf_out[2 * i + 1];
            if (!std::isfinite(l)) l = 0.0f;
            if (!std::isfinite(r)) r = 0.0f;
            /* clip guard at +-1.0 to protect speakers / hardware */
            if (l > 1.0f) l = 1.0f; else if (l < -1.0f) l = -1.0f;
            if (r > 1.0f) r = 1.0f; else if (r < -1.0f) r = -1.0f;
            p->out_l[off + i] = l;
            p->out_r[off + i] = r;
            float al = fabsf(l), ar = fabsf(r);
            if (al > pl) pl = al;
            if (ar > pr) pr = ar;
        }
        off += (unsigned long)chunk;
    }
    p->frames_total += n;
    p->frames_since_spec += (uint32_t)n;
    p->peak_l = pl;
    p->peak_r = pr;

    /* Publish meter + spectrum to the GUI about every ~40 ms. */
    if (p->shm && p->frames_since_spec >= (uint32_t)(p->sample_rate / 25)) {
        FxSharedState *s = (FxSharedState *)p->shm;
        float spec[FX_SPECTRUM_BANDS] = {0};
        if (!getenv("FX_NO_SPECTRUM")) fxdsp_get_spectrum(p->engine, spec, 10);
        s->peak_left = pl;
        s->peak_right = pr;
        memcpy(s->spectrum, spec, sizeof(spec));
        s->processed_frames_low = (uint32_t)(p->frames_total & 0xffffffffu);
        s->processed_frames_high = (uint32_t)(p->frames_total >> 32);
        __atomic_fetch_add(&s->spectrum_seq, 1u, __ATOMIC_RELEASE);
        p->frames_since_spec = 0;
        p->peak_l *= 0.5f; /* decay */
        p->peak_r *= 0.5f;
    }
    p->spec_ticks++;
}

static void ladspa_deactivate(LADSPA_Handle) {}

static void ladspa_cleanup(LADSPA_Handle h)
{
    PluginInstance *p = (PluginInstance *)h;
    if (!p) return;
    if (p->engine) fxdsp_destroy(p->engine);
    if (p->shm) munmap(p->shm, p->shm_size);
    free(p->buf_in);
    free(p->buf_out);
    delete p;
}

/* ---- descriptor ---- */

static const int kPortDescriptors[4] = {
    LADSPA_PORT_INPUT | LADSPA_PORT_AUDIO,
    LADSPA_PORT_INPUT | LADSPA_PORT_AUDIO,
    LADSPA_PORT_OUTPUT | LADSPA_PORT_AUDIO,
    LADSPA_PORT_OUTPUT | LADSPA_PORT_AUDIO,
};
static const char *const kPortNames[4] = {"Input L", "Input R", "Output L", "Output R"};
/* PortRangeHints unused for audio ports; provide dummy structs (3 ulongs each in LADSPA). */
struct LADSPA_PortRangeHint_raw { LADSPA_Data LowerBound, UpperBound; unsigned long HintDescriptor; };
static const struct LADSPA_PortRangeHint_raw kHints[4] = {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}};

static const LADSPA_Descriptor_stub kDescriptor = {
    0x46585301,
    "fxsound_linux",
    LADSPA_PROPERTY_HARD_RT_CAPABLE,
    "FxSound Linux Processor",
    "FxSound for Linux (DSP by FxSound LLC, AGPL-3.0)",
    "AGPL-3.0-or-later",
    4,
    kPortDescriptors,
    kPortNames,
    kHints,
    nullptr,
    ladspa_instantiate,
    ladspa_connect_port,
    ladspa_activate,
    ladspa_run,
    nullptr,
    nullptr,
    ladspa_deactivate,
    ladspa_cleanup,
};

extern "C" __attribute__((visibility("default")))
const LADSPA_Descriptor_stub *ladspa_descriptor(unsigned long index)
{
    return index == 0 ? &kDescriptor : nullptr;
}
