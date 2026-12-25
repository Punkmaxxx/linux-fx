/*
 * Loads libfxsound_ladspa.so exactly like PipeWire's filter-chain does
 * (ladspa_descriptor + instantiate + connect_port + run), drives a
 * synthetic tone and reports the measured output.
 *
 * Settings come from the shared-memory state file (FXSOUND_SHM or the
 * default path), written by the Python GUI/CLI and test scripts.
 */
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <dlfcn.h>
#include <unistd.h>
#include <time.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>

#include "fx_shm.h"

typedef float LADSPA_Data;
typedef void *LADSPA_Handle;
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
} LADSPA_Descriptor;

typedef const LADSPA_Descriptor *(*desc_fn)(unsigned long);

static const double PI = 3.14159265358979323846;

static double tone_amp(const std::vector<float> &buf, int frames, double f, double sr)
{
    double re = 0, im = 0;
    for (int i = 0; i < frames; i++) {
        double ph = 2.0 * PI * f * i / sr;
        re += buf[i] * cos(ph);
        im += buf[i] * sin(ph);
    }
    return 2.0 * sqrt(re * re + im * im) / frames;
}

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: %s <plugin.so> [freq=1000] [amp=0.25] [secs=1.0]\n", argv[0]);
        return 2;
    }
    const char *so = argv[1];
    double freq = argc > 2 ? atof(argv[2]) : 1000.0;
    double amp = argc > 3 ? atof(argv[3]) : 0.25;
    double secs = argc > 4 ? atof(argv[4]) : 1.0;
    const int sr = 48000;
    int frames = (int)(secs * sr);

    void *h = dlopen(so, RTLD_NOW);
    if (!h) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 3; }
    desc_fn df = (desc_fn)dlsym(h, "ladspa_descriptor");
    if (!df) { fprintf(stderr, "no ladspa_descriptor\n"); return 4; }
    const LADSPA_Descriptor *d = df(0);
    if (!d) { fprintf(stderr, "no descriptor 0\n"); return 5; }

    /* Ensure the shared state exists so instantiate's engine sees it. */
    LADSPA_Handle inst = d->instantiate(d, sr);
    if (!inst) { fprintf(stderr, "instantiate failed\n"); return 6; }

    std::vector<float> inL(frames), inR(frames), outL(frames), outR(frames);
    for (int i = 0; i < frames; i++) {
        float s = (float)(amp * sin(2 * PI * freq * i / sr));
        inL[i] = inR[i] = s;
        outL[i] = outR[i] = 0.0f;
    }
    /* Process in PipeWire-like 1024-frame blocks (fresh port pointers each run) */
    std::vector<float> blk_in_l(1024), blk_in_r(1024), blk_out_l(1024), blk_out_r(1024);
    d->connect_port(inst, 0, blk_in_l.data());
    d->connect_port(inst, 1, blk_in_r.data());
    d->connect_port(inst, 2, blk_out_l.data());
    d->connect_port(inst, 3, blk_out_r.data());
    if (d->activate) d->activate(inst);
    int off = 0;
    while (off < frames) {
        int n = (frames - off) > 1024 ? 1024 : (frames - off);
        for (int i = 0; i < n; i++) { blk_in_l[i] = inL[off + i]; blk_in_r[i] = inR[off + i]; }
        d->run(inst, (unsigned long)n);
        for (int i = 0; i < n; i++) { outL[off + i] = blk_out_l[i]; outR[off + i] = blk_out_r[i]; }
        off += n;
    }

    int bad = 0;
    for (int i = 0; i < frames; i++) {
        if (!std::isfinite(outL[i]) || !std::isfinite(outR[i])) bad++;
    }
    {
        const char *dump = getenv("FX_PROBE_DUMP");
        if (dump && *dump) {
            FILE *f = fopen(dump, "wb");
            if (f) { fwrite(outL.data(), sizeof(float), frames, f); fclose(f); }
        }
    }
    double in_amp = tone_amp(inL, frames, freq, sr);
    double out_amp = tone_amp(outL, frames, freq, sr);
    double h2 = tone_amp(outL, frames, 2 * freq, sr);
    double h3 = tone_amp(outL, frames, 3 * freq, sr);
    double gain_db = 20.0 * log10((out_amp > 1e-12 ? out_amp : 1e-12) / (in_amp > 1e-12 ? in_amp : 1e-12));
    double thd_db = 20.0 * log10((sqrt(h2 * h2 + h3 * h3) > 1e-12 ? sqrt(h2 * h2 + h3 * h3) : 1e-12) / (out_amp > 1e-12 ? out_amp : 1e-12));

    /* Read feedback fields straight from shared memory (peak/spectrum/frames) */
    float peak_l = 0, peak_r = 0;
    uint32_t spec_seq = 0;
    uint64_t processed = 0;
    float spec[FX_SPECTRUM_BANDS] = {0};
    const char *shm_env = getenv("FXSOUND_SHM");
    std::string path;
    if (shm_env && *shm_env) path = shm_env;
    else {
        const char *xdg = getenv("XDG_RUNTIME_DIR");
        char buf[512];
        if (xdg && *xdg) snprintf(buf, sizeof buf, "%s/fxsound-linux/state.shm", xdg);
        else snprintf(buf, sizeof buf, "/tmp/fxsound-linux-%u/state.shm", (unsigned)getuid());
        path = buf;
    }
    int fd = open(path.c_str(), O_RDONLY);
    if (fd >= 0) {
        void *m = mmap(nullptr, sizeof(FxSharedState), PROT_READ, MAP_SHARED, fd, 0);
        close(fd);
        if (m != MAP_FAILED) {
            FxSharedState *s = (FxSharedState *)m;
            peak_l = s->peak_left; peak_r = s->peak_right;
            spec_seq = s->spectrum_seq;
            processed = ((uint64_t)s->processed_frames_high << 32) | s->processed_frames_low;
            for (int i = 0; i < FX_SPECTRUM_BANDS; i++) spec[i] = s->spectrum[i];
            munmap(m, sizeof(FxSharedState));
        }
    }

    printf("{\"plugin\":\"%s\",\"label\":\"%s\",\"ports\":%lu,\"frames\":%d,"
           "\"in_amp\":%.6f,\"out_amp\":%.6f,\"gain_db\":%.3f,\"thd_db\":%.2f,"
           "\"bad\":%d,\"peak_l\":%.4f,\"peak_r\":%.4f,\"spec_seq\":%u,"
           "\"processed\":%llu,\"spectrum0\":%.4f,\"spectrum5\":%.4f}\n",
           d->Name, d->Label, d->PortCount, frames, in_amp, out_amp, gain_db, thd_db,
           bad, peak_l, peak_r, spec_seq, (unsigned long long)processed,
           spec[0], spec[5]);

    if (d->deactivate) d->deactivate(inst);
    if (d->cleanup) d->cleanup(inst);
    dlclose(h);
    return 0;
}
