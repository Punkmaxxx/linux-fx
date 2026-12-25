/*
 * Linux compatibility shim for FxSound's Windows-only DSP sources.
 * Part of FxSound for Linux (AGPL-3.0-or-later).
 *
 * Provides the small subset of <windows.h> that the FxSound DSP
 * (DfxDsp + ptechDsp + ptutil) actually uses.
 */
#ifndef _FX_LINUX_WINDOWS_H_
#define _FX_LINUX_WINDOWS_H_

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <wchar.h>
#include <ctype.h>
#include <wctype.h>
#include <unistd.h>

/* Windows scalar types (LP64 Linux: long is 64-bit; the DSP code
 * mostly treats long as an arithmetic type and works fine). */
typedef int BOOL;
typedef unsigned char BYTE;
typedef uint16_t WORD;
typedef uint32_t DWORD;
typedef int32_t LONG;
typedef uint32_t ULONG;
typedef uint32_t UINT;
typedef uintptr_t DWORD_PTR;
typedef void *LPSECURITY_ATTRIBUTES;
typedef const char *LPCTSTR;
typedef char *LPTSTR;
typedef int32_t HRESULT;
typedef void *HANDLE;
typedef void *HINSTANCE;
typedef void *HMODULE;
typedef void *HWND;
typedef void *HDC;
typedef void *HICON;
typedef uintptr_t WPARAM;
typedef intptr_t LPARAM;
typedef intptr_t LRESULT;
typedef wchar_t WCHAR;
typedef unsigned long FILETIME_t_unused;
typedef struct { uint32_t dwLowDateTime; uint32_t dwHighDateTime; } FILETIME;
typedef struct { uint32_t Data1; uint16_t Data2; uint16_t Data3; uint8_t Data4[8]; } GUID;
typedef struct { uint16_t wYear, wMonth, wDayOfWeek, wDay, wHour, wMinute, wSecond, wMilliseconds; } SYSTEMTIME;
typedef FILETIME *LPFILETIME;
typedef SYSTEMTIME *LPSYSTEMTIME;
#ifndef S_OK
#define S_OK 0
#endif
#define FORMAT_MESSAGE_FROM_SYSTEM 0x00001000
#ifndef CP_ACP
#define CP_ACP 0
#define CP_UTF8 65001
#define MB_PRECOMPOSED 0x00000001
#define MB_ERR_INVALID_CHARS 0x00000008
#endif
#define MAX_PATH 260
typedef char CHAR;
typedef const char *LPCSTR;
typedef char *LPSTR;
typedef const wchar_t *LPCWSTR;
typedef wchar_t *LPWSTR;

#ifndef TRUE
#define TRUE 1
#endif
#ifndef FALSE
#define FALSE 0
#endif

/* Calling convention / pointer-attribute no-ops. */
#ifndef FAR
#define FAR
#endif
#ifndef NEAR
#define NEAR
#endif
#ifndef WINAPI
#define WINAPI
#endif
#ifndef CALLBACK
#define CALLBACK
#endif
#ifndef PASCAL
#define PASCAL
#endif
#ifndef __cdecl
#define __cdecl
#endif
#ifndef __stdcall
#define __stdcall
#endif
#ifndef _stdcall
#define _stdcall
#endif

/* MessageBox flags. */
#define MB_OK              0x00000000
#define MB_OKCANCEL        0x00000001
#define MB_ICONERROR       0x00000010
#define MB_ICONWARNING     0x00000030
#define MB_ICONINFORMATION 0x00000040
#define MB_TASKMODAL       0x00002000
#define MB_SETFOREGROUND   0x00010000
#define IDOK 1
#define IDCANCEL 2

/* MessageBox family: print to stderr, never block. */
#ifdef __cplusplus
extern "C" {
#endif
int MessageBoxA(HWND hWnd, const char *text, const char *caption, UINT type);
int MessageBoxW(HWND hWnd, const wchar_t *text, const wchar_t *caption, UINT type);
#ifdef __cplusplus
}
#endif
#define MessageBox MessageBoxA

#ifndef WIN32
/* Legacy non-WIN32 build uses NOT_OKAY == 1 from codedefs.h */
#endif

/* MSVC CRT compatibility (declared here so all DSP sources see them
 * after including windows.h early in each file). */
#ifdef __cplusplus
extern "C" {
#endif

/* Old-style MSVC swprintf(buf, fmt, ...) with Windows wide-%s semantics.
 * Also tolerates the sized swprintf(buf, count, fmt, ...) variant. */
int fx_swprintf(wchar_t *buffer, ...);
int fx_swscanf(const wchar_t *buffer, const wchar_t *format, ...);
long _wtoi(const wchar_t *s);
long _wtol(const wchar_t *s);
double _wtof(const wchar_t *s);
int _wfopen_s(FILE **fp, const wchar_t *path, const wchar_t *mode);
int _stricmp(const char *a, const char *b);
int _strnicmp(const char *a, const char *b, size_t n);
void Sleep(DWORD ms);
int SHGetSpecialFolderPathA(HWND hwnd, char *path, int csidl, BOOL create);
int SHGetSpecialFolderPathW(HWND hwnd, wchar_t *path, int csidl, BOOL create);
int SHGetSpecialFolderPath(HWND hwnd, wchar_t *path, int csidl, BOOL create);

#ifdef __cplusplus
}
#endif

/* Route the MSVC names to our implementations.  This header is included
 * before <stdio.h>/<wchar.h> declarations in the DSP sources, so the
 * libc prototypes below become prototypes for our own functions. */
#define swprintf fx_swprintf
#define swscanf fx_swscanf

/* Special folder ids used by the DSP (values match Windows' CSIDL). */
#define CSIDL_APPDATA        0x001a
#define CSIDL_COMMON_APPDATA 0x0023
#define CSIDL_PERSONAL       0x0005
#define CSIDL_PROGRAM_FILES  0x0026
#define CSIDL_PROGRAM_FILES_COMMON 0x002b

#define wsprintf fx_swprintf
#define wsprintfW fx_swprintf
#ifdef __cplusplus
extern "C" {
#endif
int MultiByteToWideChar(UINT cp, DWORD flags, const char *src, int srclen, wchar_t *dst, int dstlen);
int WideCharToMultiByte(UINT cp, DWORD flags, const wchar_t *src, int srclen, char *dst, int dstlen, const char *def, BOOL *used);
int CompareFileTime(const FILETIME *a, const FILETIME *b);
DWORD FormatMessageW(DWORD flags, const void *src, DWORD msgid, DWORD lang, wchar_t *buf, DWORD size, void *args);
#define FormatMessage FormatMessageW
#ifdef __cplusplus
}
#endif
#ifdef __cplusplus
int CoCreateGuid(GUID *g);
int StringFromGUID2(const GUID &g, wchar_t *s, int cch);
#endif

/* MSVC keyword-style 64-bit type; used as 'unsigned __int64' in headers. */
#ifndef __int64
#define __int64 long long
#endif

typedef void *(*fx_proc_t)(void);
static inline HMODULE LoadLibrary(const wchar_t *p) { (void)p; return NULL; }
static inline HMODULE LoadLibraryA(const char *p) { (void)p; return NULL; }
static inline int FreeLibrary(HMODULE h) { (void)h; return 1; }
static inline fx_proc_t GetProcAddress(HMODULE h, const char *n) { (void)h; (void)n; return NULL; }

#ifdef __cplusplus
extern "C" {
#endif
DWORD GetLastError(void);
int _wcsicmp(const wchar_t *a, const wchar_t *b);
wchar_t *wcstok_s(wchar_t *str, const wchar_t *delim, wchar_t **ctx);
#ifdef __cplusplus
}
#endif

#endif /* _FX_LINUX_WINDOWS_H_ */
