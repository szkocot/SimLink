#pragma once
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
// Only the platform's hardware-facing surface used by the component.
// This is not a USB stack or a substitute for the real descriptor compiler.
struct tinyusb_config_t {
    struct {
        const uint8_t *full_speed_config;
        const char **string;
        size_t string_count;
    } descriptor;
};
esp_err_t tinyusb_driver_install(const tinyusb_config_t *config);
esp_err_t tinyusb_driver_uninstall();
#define TUD_CONFIG_DESC_LEN 9
#define TUD_HID_DESC_LEN 25
#define TUD_CONFIG_DESCRIPTOR(...) 0
#define TUD_HID_DESCRIPTOR(...) 0
#define HID_ITF_PROTOCOL_NONE 0
