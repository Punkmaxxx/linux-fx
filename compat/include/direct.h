/* direct.h shim: Windows _mkdir/_access. */
#include "windows.h"
static inline int _mkdir(const char *p) { return 0; }
