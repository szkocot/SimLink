// This application exercises the *same* entry point as a future paired receiver.
// No radio or network stack is initialized; only the BOOT button generates input.
#include "simlink_hid.h"
#include "demo.h"
#include "driver/gpio.h"
#include "esp_check.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

extern "C" void app_main(void) {
    gpio_config_t button{};
    button.pin_bit_mask = 1ULL << GPIO_NUM_0;
    button.mode = GPIO_MODE_INPUT;
    button.pull_up_en = GPIO_PULLUP_ENABLE;
    ESP_ERROR_CHECK(gpio_config(&button));
    ESP_ERROR_CHECK(simlink_hid_start());
    DemoInput demo;
    bool previous = false;
    unsigned next_aux = 0;
    for (;;) {
        bool pressed = gpio_get_level(GPIO_NUM_0) == 0;
        uint64_t now = esp_timer_get_time();
        uint16_t ch[8];
        demo.sample(pressed, static_cast<uint32_t>(now/1000), ch);
        if (pressed) {
            // Deliberately stagger the synthetic buttons to exercise the exact
            // partial-snapshot API used by a future validated input producer.
            const uint16_t mask = 0x0f | (1u << (4 + next_aux));
            simlink_hid_submit_partial(ch, 8, mask, now);
            next_aux = (next_aux + 1) % 4;
        } else if (previous) {
            simlink_hid_disconnect();
            next_aux = 0;
        }
        previous = pressed;
        vTaskDelay(1);
    }
}
