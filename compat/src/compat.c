/*
 * Linux compatibility shims for MSVC/Win32 runtime functions used by the
 * FxSound DSP sources.  Part of FxSound for Linux (AGPL-3.0-or-later).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <wchar.h>
#include <ctype.h>
#include <unistd.h>
#include <stdint.h>
#include <errno.h>
#include <wctype.h>
#include <locale.h>

#include <stdarg.h>
static int swprintf_n(wchar_t *b, size_t n, const wchar_t *f, ...) { va_list ap; va_start(ap, f); int r = vswprintf(b, n, f, ap); va_end(ap); return r; }
int fx_translate_fmt(const wchar_t *in, wchar_t *out, size_t out_n, int scanf_mode)
{
    size_t o = 0;
    const wchar_t *p = in;
    #define PUT(ch) do { if (o + 1 < out_n) out[o++] = (ch); } while (0)
    while (*p && o + 4 < out_n) {
        if (*p != L'%') { PUT(*p++); continue; }
        PUT(*p++);
        if (*p == L'%') { PUT(*p++); continue; }
        /* flags / width / precision */
        while (*p && wcschr(L"-+ #0", *p)) { PUT(*p++); }
        while (*p && iswdigit((wint_t)*p)) { PUT(*p++); }
        if (*p == L'*') { PUT(*p++); }
        if (*p == L'.') {
            PUT(*p++);
            while (*p && iswdigit((wint_t)*p)) { PUT(*p++); }
        }
        /* length modifiers in MSVC: h, hh, l, ll, w, I64, I32 */
        int had_len = 0;
        int is_h = 0;
        if (p[0] == L'I' && p[1] == L'6' && p[2] == L'4') { PUT(*p++); PUT(*p++); PUT(*p++); had_len = 1; }
        else if (p[0] == L'I' && p[1] == L'3' && p[2] == L'2') { PUT(*p++); PUT(*p++); PUT(*p++); had_len = 1; }
        else if (*p == L'h') { is_h = 1; PUT(*p++); had_len = 1; if (*p == L'h') { PUT(*p++); } }
        else if (*p == L'l') { PUT(*p++); had_len = 1; if (*p == L'l') { PUT(*p++); } }
        else if (*p == L'w') { /* wchar length modifier: drop it, wide is default in MSVC */ p++; had_len = 1; }
        wchar_t conv = *p;
        if (!conv) break;
        p++;
        if (conv == L's' || conv == L'S' || conv == L'c' || conv == L'C') {
            if (!had_len) {
                /* MSVC wide functions: %s/%c are wide; %S/%C are narrow. */
                if (conv == L's') { PUT(L'l'); PUT(L's'); }
                else if (conv == L'c') { PUT(L'l'); PUT(L'c'); }
                else if (conv == L'S') { PUT(L's'); }
                else { PUT(L'c'); }
            } else if (is_h) {
                /* %hs/%hc = narrow characters on MSVC; glibc is same with plain %s. */
                PUT(conv);
            } else {
                PUT(conv);
            }
        } else {
            PUT(conv);
        }
    }
    out[o] = 0;
    #undef PUT
    return (scanf_mode ? 0 : 0);
}

int fx_swprintf(wchar_t *buffer, ...)
{
    va_list ap;
    wchar_t tfmt[2048];
    const wchar_t *fmt;
    size_t limit;
    uintptr_t second;

    if (!buffer) return -1;
    va_start(ap, buffer);
    /* x86_64 SysV: pointers and integers share GP registers, so this both
     * detects the legacy 2-arg MSVC swprintf(buf, fmt, ...) and tolerates
     * the sized C99-style swprintf(buf, count, fmt, ...) calls. */
    second = va_arg(ap, uintptr_t);
    if (second > 0 && second <= (uintptr_t)0x100000) {
        limit = (size_t)second;
        fmt = va_arg(ap, const wchar_t *);
    } else {
        limit = 1023;
        fmt = (const wchar_t *)second;
    }
    if (!fmt) { va_end(ap); buffer[0] = 0; return 0; }
    fx_translate_fmt(fmt, tfmt, 2048, 0);
    int r = vswprintf(buffer, limit, tfmt, ap);
    va_end(ap);
    if (r < 0) { buffer[0] = 0; return 0; } /* legacy callers ignore errors */
    return r;
}

int fx_swscanf(const wchar_t *buffer, const wchar_t *format, ...)
{
    va_list ap;
    wchar_t tfmt[1024];
    fx_translate_fmt(format, tfmt, 1024, 1);
    va_start(ap, format);
    int r = vswscanf(buffer, tfmt, ap);
    va_end(ap);
    return r;
}

long _wtoi(const wchar_t *s)
{
    if (!s) return 0;
    return (long)wcstol(s, NULL, 10);
}

long _wtol(const wchar_t *s)
{
    if (!s) return 0;
    return (long)wcstol(s, NULL, 10);
}

unsigned int GetLastError(void) { return 0; }
int CompareFileTime(const void *a, const void *b) {
    const unsigned long long *x = (const unsigned long long *)a, *y = (const unsigned long long *)b;
    if (!x || !y) return 0;
    unsigned long long xv = *x, yv = *y;
    return xv < yv ? -1 : (xv > yv ? 1 : 0);
}
int MultiByteToWideChar(unsigned int cp, unsigned int flags, const char *src, int srclen, wchar_t *dst, int dstlen) {
    (void)cp;(void)flags;
    if (!src) return 0;
    if (srclen < 0) srclen = (int)strlen(src) + 1;
    if (!dst || dstlen <= 0) return srclen;
    mbstate_t st; memset(&st, 0, sizeof(st));
    size_t n = mbsrtowcs(dst, &src, (size_t)dstlen, &st);
    if (n == (size_t)-1) return 0;
    if (srclen > 0 && (int)n < dstlen) dst[n] = 0;
    return (int)n;
}
int WideCharToMultiByte(unsigned int cp, unsigned int flags, const wchar_t *src, int srclen, char *dst, int dstlen, const char *def, int *used) {
    (void)cp;(void)flags;(void)def;(void)used;
    if (!src) return 0;
    if (srclen < 0) srclen = (int)wcslen(src) + 1;
    if (!dst || dstlen <= 0) return srclen * 4;
    mbstate_t st; memset(&st, 0, sizeof(st));
    size_t n = wcsrtombs(dst, &src, (size_t)dstlen, &st);
    if (n == (size_t)-1) return 0;
    if (srclen > 0 && (int)n < dstlen) dst[n] = 0;
    return (int)n;
}
int _wcsicmp(const wchar_t *a, const wchar_t *b) { return wcscasecmp(a, b); }
wchar_t *wcstok_s(wchar_t *str, const wchar_t *delim, wchar_t **ctx) { (void)ctx; return wcstok(str, delim, NULL); }
unsigned int FormatMessageW(unsigned int flags, const void *src, unsigned int msgid, unsigned int lang, wchar_t *buf, unsigned int size, void *args) {
    (void)flags;(void)src;(void)lang;(void)args;
    if (buf && size) swprintf_n(buf, size, L"Windows error %u", msgid);
    return buf ? 1 : 0;
}
double _wtof(const wchar_t *s)
{
    if (!s) return 0.0;
    return wcstod(s, NULL);
}

int _wfopen_s(FILE **fp, const wchar_t *path, const wchar_t *mode)
{
    char p[2048], m[16];
    if (!fp || !path || !mode) return EINVAL;
    wcstombs(p, path, sizeof(p) - 1);
    p[sizeof(p) - 1] = 0;
    wcstombs(m, mode, sizeof(m) - 1);
    m[sizeof(m) - 1] = 0;
    *fp = fopen(p, m);
    return *fp ? 0 : -1;
}

int _stricmp(const char *a, const char *b)
{
    return strcasecmp(a, b);
}

int _strnicmp(const char *a, const char *b, size_t n)
{
    return strncasecmp(a, b, n);
}

void Sleep(unsigned int ms)
{
    usleep(ms * 1000);
}

#define FX_MSG_MAX 4096
int MessageBoxA(void *hWnd, const char *text, const char *caption, unsigned int type)
{
    (void)hWnd; (void)type;
    fprintf(stderr, "FxSound DSP message: %s%s%s\n", caption ? caption : "", caption ? ": " : "", text ? text : "");
    return 1;
}
int MessageBoxW(void *hWnd, const wchar_t *text, const wchar_t *caption, unsigned int type)
{
    char t[FX_MSG_MAX], c[512];
    (void)hWnd; (void)type;
    if (text) wcstombs(t, text, sizeof(t) - 1); else t[0] = 0;
    if (caption) wcstombs(c, caption, sizeof(c) - 1); else c[0] = 0;
    t[sizeof(t) - 1] = 0; c[sizeof(c) - 1] = 0;
    fprintf(stderr, "FxSound DSP message: %s%s%s\n", c, c[0] ? ": " : "", t);
    return 1;
}

int SHGetSpecialFolderPathA(void *hwnd, char *path, int csidl, int create)
{
    const char *home = getenv("HOME");
    const char *xdg = getenv("XDG_CONFIG_HOME");
    (void)hwnd; (void)create;
    if (!path) return 0;
    if (csidl == 0x001a || csidl == 0x0023) { /* APPDATA / COMMON_APPDATA */
        if (xdg && *xdg) snprintf(path, 1024, "%s", xdg);
        else snprintf(path, 1024, "%s/.config", home ? home : "/tmp");
        return 1;
    }
    snprintf(path, 1024, "%s", home ? home : "/tmp");
    return 1;
}

int SHGetSpecialFolderPathW(void *hwnd, wchar_t *path, int csidl, int create)
{
    char tmp[1024];
    if (!SHGetSpecialFolderPathA(hwnd, tmp, csidl, create)) return 0;
    if (!path) return 0;
    mbstowcs(path, tmp, 1023);
    path[1023] = 0;
    return 1;
}

int SHGetSpecialFolderPath(void *hwnd, wchar_t *path, int csidl, int create)
{
    return SHGetSpecialFolderPathW(hwnd, path, csidl, create);
}
