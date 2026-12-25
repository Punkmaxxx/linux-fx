/*
 * Forced-include for the legacy Power Technology DSP C sources.
 *
 * The DSP was written for 32-bit Windows where sizeof(long) == 4 (same as
 * float/int).  Its sample buffers and DSP memory are indexed as long* and
 * aliased with float*, so on 64-bit Linux we must make `long` 32-bit for
 * these translation units.  All system headers are pulled in first so the
 * macro cannot corrupt their declarations.
 */
#ifndef FX_PREINCLUDE_C_H
#define FX_PREINCLUDE_C_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>
#include <math.h>
#include <time.h>
#include <wchar.h>
#include <wctype.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <float.h>
#include <unistd.h>
#include <locale.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <fcntl.h>

#ifndef FX_NO_LONG32
#define long int
#endif

#endif /* FX_PREINCLUDE_C_H */
