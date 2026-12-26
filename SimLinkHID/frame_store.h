#pragma once
#include <stddef.h>
#include "axes.h"

// One producer, one latest snapshot. The platform adapter must serialize access.
// Both timestamps are microseconds from the SAME monotonic 64-bit clock.
// Buttons can arrive independently of the primary four axes. An update may not
// make an unobserved (or stale) channel appear fresh.
class FrameStore {
  static constexpr uint8_t all_mask_ = 0xff, primary_mask_ = 0x0f;
  static constexpr uint64_t button_timeout_us_ = 250000;
  uint16_t channels_[8]{};
  uint64_t channel_stamp_[8]{}, stamp_{0};
  uint8_t valid_mask_{0};
  bool have_stamp_{false};

  bool fresh(unsigned i, uint64_t now, uint64_t timeout) const {
    return (valid_mask_ & (1u << i)) && channel_stamp_[i] <= now &&
           now - channel_stamp_[i] < timeout;
  }
  bool primaryFresh(uint64_t now) const {
    for (unsigned i = 0; i < 4; ++i) if (!fresh(i, now, kTimeoutUs)) return false;
    return true;
  }
public:
  bool submit(const uint16_t *src, size_t count, uint64_t received, uint64_t now) {
    return submitPartial(src, count, all_mask_, received, now);
  }
  bool submitPartial(const uint16_t *src, size_t count, uint16_t updated_mask,
                     uint64_t received, uint64_t now) {
    if (!src || count < 8 || !updated_mask || (updated_mask & ~all_mask_) ||
        received > now || now - received >= kTimeoutUs ||
        (have_stamp_ && received <= stamp_)) return false;
    // Validate the entire update before ever changing stored state.
    for (unsigned i = 0; i < 8; ++i)
      if ((updated_mask & (1u << i)) && src[i] > 2047) return false;
    // A gap in a previously complete primary snapshot invalidates every old
    // channel, even if the source forgot to call invalidate() on loss.
    if ((valid_mask_ & primary_mask_) == primary_mask_ && !primaryFresh(received))
      valid_mask_ = 0;
    for (unsigned i = 0; i < 8; ++i) {
      if (!(updated_mask & (1u << i))) continue;
      channels_[i] = src[i];
      channel_stamp_[i] = received;
    }
    valid_mask_ |= static_cast<uint8_t>(updated_mask);
    stamp_ = received; have_stamp_ = true;
    return true;
  }
  void invalidate(uint64_t now) {
    if (!have_stamp_ || now > stamp_) stamp_ = now;
    valid_mask_ = 0; have_stamp_ = true;
  }
  JoystickReport read(uint64_t now) {
    if (!have_stamp_ || stamp_ > now) return neutralReport();
    if (!primaryFresh(now)) {
      // A software-visible input gap must also clear cached button state if
      // a delayed (but still young) primary update arrives after this poll.
      if ((valid_mask_ & primary_mask_) == primary_mask_) valid_mask_ = 0;
      return neutralReport();
    }
    JoystickReport report = makeReport(channels_, true, 0);
    for (unsigned i = 0; i < 4; ++i)
      if (!fresh(i + 4, now, button_timeout_us_)) report.buttons &= ~(1u << i);
    return report;
  }
};
