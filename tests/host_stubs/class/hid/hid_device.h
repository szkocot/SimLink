#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef enum { HID_REPORT_TYPE_INVALID, HID_REPORT_TYPE_INPUT, HID_REPORT_TYPE_OUTPUT, HID_REPORT_TYPE_FEATURE } hid_report_type_t;
bool tud_hid_ready();
bool tud_hid_report(uint8_t id, const void *report, uint16_t size);
extern "C" const uint8_t *tud_hid_descriptor_report_cb(uint8_t instance);
extern "C" uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t id, hid_report_type_t type, uint8_t *dst, uint16_t size);
extern "C" void tud_hid_set_report_cb(uint8_t instance, uint8_t id, hid_report_type_t type, const uint8_t *data, uint16_t size);
