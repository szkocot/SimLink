#include "simlink_hid.h"
#include "esp_timer.h"
#include "tinyusb.h"
#include "class/hid/hid_device.h"
#include "hid_layout.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>

// Only the USB controller, clock and RTOS are emulated. The poll task, report
// callbacks, descriptor, C input adapter and FrameStore are production code.
static int64_t clock_us = 100;
extern "C" int64_t esp_timer_get_time(void) { return clock_us; }
static bool ready = false, accept_report = true, task_ok = true, install_ok = true;
static unsigned install_attempts, uninstalls, report_attempts;
static void (*poll_task)(void *) = nullptr;
static std::array<uint8_t, 9> sent{};
static uint8_t sent_id;
esp_err_t tinyusb_driver_install(const tinyusb_config_t *cfg) {
    assert(cfg->descriptor.full_speed_config && cfg->descriptor.string_count == 5);
    assert(std::strcmp(cfg->descriptor.string[2], "SimLink USB Joystick") == 0);
    ++install_attempts;
    return install_ok ? ESP_OK : ESP_ERR_INVALID_STATE;
}
esp_err_t tinyusb_driver_uninstall() { ++uninstalls; return ESP_OK; }
int xTaskCreate(void (*task)(void *), const char *, unsigned stack, void *, unsigned, void *) {
    assert(stack >= 2048);
    if (!task_ok) return 0;
    poll_task = task;
    return 1;
}
struct Yield {};
void vTaskDelay(unsigned ticks) { assert(ticks == 1); throw Yield{}; }
bool tud_hid_ready() { return ready; }
bool tud_hid_report(uint8_t id, const void *report, uint16_t size) {
    ++report_attempts;
    assert(size == sent.size());
    if (!accept_report) return false;
    std::memcpy(sent.data(), report, size); sent_id = id;
    return true;
}
static void poll() {
    assert(poll_task);
    try { poll_task(nullptr); assert(false && "The report task must yield"); }
    catch (const Yield&) {}
}
static const std::array<uint8_t,9> neutral = {0,0,0,0,1,128,0,0,0};
static const std::array<uint8_t,9> active = {1,128,255,127,255,127,0,0,9};
int main() {
    install_ok = false;
    assert(simlink_hid_start() == ESP_ERR_INVALID_STATE && !poll_task);
    install_ok = true; task_ok = false;
    assert(simlink_hid_start() == ESP_ERR_NO_MEM && uninstalls == 1 && !poll_task);
    task_ok = true;
    assert(simlink_hid_start() == ESP_OK && poll_task && install_attempts == 3);
    assert(simlink_hid_start() == ESP_ERR_INVALID_STATE && install_attempts == 3);
    assert(tud_hid_descriptor_report_cb(0) && !tud_hid_descriptor_report_cb(1));
    assert(std::memcmp(tud_hid_descriptor_report_cb(0), kReportDescriptor, sizeof(kReportDescriptor)) == 0);
    poll(); assert(report_attempts == 0);
    ready = true; poll(); assert(sent == neutral && sent_id == kReportId);
    uint16_t ch[8] = {172,1811,1811,992,1792,191,191,1792};
    assert(simlink_hid_submit(ch, 8, clock_us)); poll(); assert(sent == active);
    // Host polling / GET_REPORT sees the same exact payload bytes as the task.
    std::array<uint8_t,9> buf{};
    assert(tud_hid_get_report_cb(0, kReportId, HID_REPORT_TYPE_INPUT, buf.data(), buf.size()) == buf.size());
    assert(buf == active);
    assert(tud_hid_get_report_cb(0, kReportId, HID_REPORT_TYPE_INPUT, buf.data(), 3) == 3);
    assert(!tud_hid_get_report_cb(1, kReportId, HID_REPORT_TYPE_INPUT, buf.data(), buf.size()));
    assert(!tud_hid_get_report_cb(0, 0, HID_REPORT_TYPE_INPUT, buf.data(), buf.size()));
    assert(!tud_hid_get_report_cb(0, kReportId, HID_REPORT_TYPE_FEATURE, buf.data(), buf.size()));
    assert(!tud_hid_get_report_cb(0, kReportId, HID_REPORT_TYPE_INPUT, nullptr, buf.size()));
    // Host output reports cannot inject joystick state.
    tud_hid_set_report_cb(0, kReportId, HID_REPORT_TYPE_OUTPUT, neutral.data(), neutral.size());
    poll(); assert(sent == active);
    // If USB cannot accept a report, the next successful poll must read fresh
    // input instead of retrying the previously queued value.
    accept_report = false; poll();
    clock_us += 50000; accept_report = true; poll(); assert(sent == neutral);
    ++clock_us; assert(simlink_hid_submit(ch, 8, clock_us)); poll(); assert(sent == active);
    simlink_hid_disconnect(); poll(); assert(sent == neutral);
    puts("Native USB task + callbacks: init/recovery, wire bytes, ready/busy, expiry, no host injection: OK");
}
