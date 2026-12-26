#pragma once
// Replace only the board's synchronization primitive, not the snapshot boundary.
#include <mutex>
using portMUX_TYPE = std::mutex;
#define portMUX_INITIALIZER_UNLOCKED {}
#define portENTER_CRITICAL(m) ((m)->lock())
#define portEXIT_CRITICAL(m) ((m)->unlock())
