#ifndef _FX_LINUX_CRTDBG_H_
#define _FX_LINUX_CRTDBG_H_
/* CRT debug header is a no-op on Linux. */
#define _CrtSetDbgFlag(x) (0)
#define _CRTDBG_ALLOC_MEM_DF 0
#define _CRTDBG_CHECK_ALWAYS_DF 0
#endif
