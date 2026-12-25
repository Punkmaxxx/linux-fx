/* Forced include for legacy DSP C++ sources: 32-bit long.
 * All C++ standard headers must be included BEFORE the long macro so their
 * own declarations/templates are not corrupted. */
#ifndef FX_PREINCLUDE_CPP_H
#define FX_PREINCLUDE_CPP_H
#include <string>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <array>
#include <map>
#include <atomic>
#include <iosfwd>
#include <ios>
#include <istream>
#include <ostream>
#include <sstream>
#include <limits>
#include <new>
#include <type_traits>
#include <utility>
#include <functional>
#include <exception>
#include <stdexcept>
#include <locale>
#include <cstdint>
#include <cstddef>
#include "preinclude_c.h"
#endif
