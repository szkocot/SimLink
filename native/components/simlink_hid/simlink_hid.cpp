// Simulator output only: one input-only HID interface, no serial, mouse or keyboard.
#include "simlink_hid.h"
#include "input_internal.h"
#include "hid_layout.h"
#include "esp_check.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "tinyusb.h"
#include "tinyusb_default_config.h"
#include "class/hid/hid_device.h"
#include <cstring>

#if !CONFIG_IDF_TARGET_ESP32S3
#error "This component targets ESP32-S3 USB-OTG."
#endif
// S3's internal PHY must be reserved exclusively for the USB joystick; a
// conflicting console or extra enabled USB class is a build error, not a
// runtime preference. This does not police arbitrary code in another component.
#if !defined(CONFIG_ESP_CONSOLE_NONE) || !defined(CONFIG_ESP_CONSOLE_SECONDARY_NONE) || \
    defined(CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG) || defined(CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG) || \
    defined(CONFIG_ESP_CONSOLE_USB_CDC)
#error "SimLink requires disabled primary and secondary consoles; USB-OTG owns the PHY."
#endif
// esp_tinyusb normalizes disabled class options to zero in tusb_config.h.
#if CONFIG_TINYUSB_HID_COUNT != 1 || CONFIG_TINYUSB_CDC_ENABLED || \
    CONFIG_TINYUSB_CDC_COUNT || CONFIG_TINYUSB_MSC_ENABLED || \
    CONFIG_TINYUSB_VENDOR_COUNT || CONFIG_TINYUSB_MIDI_COUNT || \
    CONFIG_TINYUSB_DFU_MODE_DFU || CONFIG_TINYUSB_DFU_MODE_DFU_RUNTIME || \
    CONFIG_TINYUSB_NET_MODE_ECM_RNDIS || CONFIG_TINYUSB_NET_MODE_NCM || CONFIG_TINYUSB_BTH_ENABLED
#error "SimLink requires exactly one USB HID interface and no extra USB classes."
#endif
static bool started = false;
static const char lang[] = {0x09,0x04};
static const char *strings[] = {lang, "SimLink", "SimLink USB Joystick", "", "Simulator joystick"};
static const uint8_t config[] = {
    TUD_CONFIG_DESCRIPTOR(1, 1, 0, TUD_CONFIG_DESC_LEN + TUD_HID_DESC_LEN, 0, 100),
    TUD_HID_DESCRIPTOR(0, 4, HID_ITF_PROTOCOL_NONE, sizeof(kReportDescriptor), 0x81, 16, 1)
};
extern "C" const uint8_t *tud_hid_descriptor_report_cb(uint8_t instance) {
    return instance == 0 ? kReportDescriptor : nullptr;
}
extern "C" uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t id,
        hid_report_type_t type, uint8_t *dst, uint16_t size) {
    if (instance || id != kReportId || type != HID_REPORT_TYPE_INPUT || !dst) return 0;
    const auto r = simlink_snapshot();
    const auto n = size < sizeof(r) ? size : sizeof(r);
    memcpy(dst, &r, n);
    return n;
}
extern "C" void tud_hid_set_report_cb(uint8_t, uint8_t, hid_report_type_t,
                                       const uint8_t *, uint16_t) {}
static void send_reports(void *) {
    for (;;) {
        if (tud_hid_ready()) {
            const auto r = simlink_snapshot();
            tud_hid_report(kReportId, &r, sizeof(r));
        }
        vTaskDelay(1); // never wait on the input producer; recheck freshness at each poll
    }
}
extern "C" esp_err_t simlink_hid_start(void) {
    if (started) return ESP_ERR_INVALID_STATE;
    tinyusb_config_t usb = TINYUSB_DEFAULT_CONFIG();
    usb.descriptor.full_speed_config = config;
    usb.descriptor.string = strings;
    usb.descriptor.string_count = sizeof(strings) / sizeof(strings[0]);
    ESP_RETURN_ON_ERROR(tinyusb_driver_install(&usb), "SimLink", "USB initialization failed");
    if (xTaskCreate(send_reports, "simlink_hid", 3072, nullptr, 4, nullptr) != pdPASS) {
        tinyusb_driver_uninstall();
        return ESP_ERR_NO_MEM;
    }
    started = true;
    return ESP_OK;
}
