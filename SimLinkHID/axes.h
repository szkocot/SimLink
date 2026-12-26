#pragma once
#include <stdint.h>

// Four signed little-endian 16-bit axes followed by four buttons and four padding bits.
// Report ID 3 is prepended by the USB stack, not by this structure.
struct __attribute__((packed)) JoystickReport {
  int16_t axes[4];
  uint8_t buttons;
};
static_assert(sizeof(JoystickReport) == 9, "Unexpected joystick report layout");
constexpr uint32_t kTimeoutUs = 50000;
inline JoystickReport neutralReport() { return {{0, 0, -32767, 0}, 0}; }
inline int16_t scaleAxis(int x) {
  if (x <= 172) return -32767;
  if (x >= 1811) return 32767;
  return static_cast<int16_t>((x - 992) * 32767 / (x < 992 ? 820 : 819));
}
// Caller supplies at least eight decoded channel values (AETR; throttle on CH3).
inline JoystickReport makeReport(const uint16_t *ch, bool valid, uint64_t age_us) {
  JoystickReport out = neutralReport();
  if (!valid || !ch || age_us >= kTimeoutUs) return out;
  for (unsigned i = 0; i < 4; ++i) {
    out.axes[i] = scaleAxis(ch[i]);
    if (ch[i+4] > 1300) out.buttons |= (1u << i);
  }
  return out;
}
