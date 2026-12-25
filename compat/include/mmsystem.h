/* Minimal mmsystem.h shim for FxSound's legacy WAV helpers (unused on Linux). */
#ifndef _FX_LINUX_MMSYSTEM_H_
#define _FX_LINUX_MMSYSTEM_H_
#include "windows.h"
typedef uint16_t MMVERSION;
typedef uint16_t MMRESULT;
typedef uint32_t FOURCC;
typedef struct { WORD wFormatTag; WORD nChannels; DWORD nSamplesPerSec; DWORD nAvgBytesPerSec; WORD nBlockAlign; WORD wBitsPerSample; WORD cbSize; } WAVEFORMATEX;
typedef struct { WAVEFORMATEX wf; } PCMWAVEFORMAT;
typedef struct { void *lpData; DWORD dwBufferLength; DWORD dwBytesRecorded; DWORD_PTR dwUser; DWORD dwFlags; DWORD dwLoops; void *lpNext; DWORD_PTR reserved; } WAVEHDR;
typedef void *HWAVE;
typedef void *HWAVEOUT;
typedef void *HWAVEIN;
typedef void *HPSTR;
typedef WAVEHDR *LPWAVEHDR;
#define WAVE_FORMAT_PCM 1
#define MMSYSERR_NOERROR 0
#define CALLBACK_NULL 0
#define WHDR_DONE 1
#define WAVE_MAPPER ((UINT)-1)
#define WOM_DONE 0x3BD
#define WIM_DATA 0x3C0
typedef void *HMMIO;
typedef struct { DWORD dwFlags; FOURCC fccType; FOURCC fccComp; DWORD dwDataOffset; DWORD dwDataSize; } MMCKINFO;
#endif
