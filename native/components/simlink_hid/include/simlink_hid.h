#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif

// Start once after boot. This component owns the S3 USB-OTG peripheral.
esp_err_t simlink_hid_start(void);
// Task context only, never ISR. Pass a complete snapshot of the owner's decoded
// channels and its acceptance time from esp_timer_get_time(). Data is copied;
// this call does not wait on USB. A rejected frame never refreshes the deadline.
bool simlink_hid_submit(const uint16_t *channels, size_t count, uint64_t accepted_us);
// For partial snapshots, set bits 0..7 only for newly decoded channels.
// The array must contain eight slots; unread slots are ignored. Both APIs
// require strictly increasing acceptance timestamps, from the same clock.
bool simlink_hid_submit_partial(const uint16_t *channels, size_t count,
                                uint16_t updated_mask, uint64_t accepted_us);
// Notify the USB side of a lost link or a changed source, even without new frames.
void simlink_hid_disconnect(void);

#ifdef __cplusplus
}
#endif
