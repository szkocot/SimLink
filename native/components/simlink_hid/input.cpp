#include "simlink_hid.h"
#include "input_internal.h"
#include "frame_store.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static FrameStore input;
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
JoystickReport simlink_snapshot() {
    portENTER_CRITICAL(&mux);
    auto r = input.read(esp_timer_get_time());
    portEXIT_CRITICAL(&mux);
    return r;
}
extern "C" bool simlink_hid_submit(const uint16_t *ch, size_t n, uint64_t accepted) {
    return simlink_hid_submit_partial(ch, n, 0xff, accepted);
}
extern "C" bool simlink_hid_submit_partial(const uint16_t *ch, size_t n,
                                           uint16_t mask, uint64_t accepted) {
    portENTER_CRITICAL(&mux);
    bool ok = input.submitPartial(ch, n, mask, accepted, esp_timer_get_time());
    portEXIT_CRITICAL(&mux);
    return ok;
}
extern "C" void simlink_hid_disconnect(void) {
    portENTER_CRITICAL(&mux);
    input.invalidate(esp_timer_get_time());
    portEXIT_CRITICAL(&mux);
}
