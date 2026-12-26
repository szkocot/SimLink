#pragma once
#include <stdint.h>
// Local bench fixture: hold BOOT after startup to sweep X/Y/Z/Rz, two seconds each.
class DemoInput {
  bool previous_{false};
  uint32_t start_ms_{0};
public:
  void sample(bool pressed, uint32_t now_ms, uint16_t (&ch)[8]) {
    const uint16_t idle[] = {992,992,172,992,191,191,191,191};
    for (unsigned i=0; i<8; ++i) ch[i] = idle[i];
    if (pressed && !previous_) start_ms_ = now_ms;
    previous_ = pressed;
    if (!pressed) return;
    uint32_t elapsed = (now_ms - start_ms_) % 8000, phase = elapsed % 2000;
    unsigned axis = elapsed / 2000;
    ch[axis] = 172 + 1639 * (phase < 1000 ? phase : 2000 - phase) / 1000;
    ch[axis+4] = 1792;
  }
};
