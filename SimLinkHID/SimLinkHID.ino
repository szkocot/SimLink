// USB-only bench firmware. Never upload to a transmitter or aircraft.
#include <Arduino.h>
#include "USB.h"
#include "USBHID.h"
#include "esp_timer.h"
#include "frame_store.h"
#include "hid_layout.h"
#include "demo.h"

#if !CONFIG_IDF_TARGET_ESP32S3 || ARDUINO_USB_MODE
#error "Select XIAO_ESP32S3 and USB-OTG (TinyUSB)."
#endif

static USBHID hid;
class SimPad : public USBHIDDevice {
public:
  SimPad() { USBHID::addDevice(this, sizeof(kReportDescriptor)); }
  uint16_t _onGetDescriptor(uint8_t *dst) override {
    memcpy(dst, kReportDescriptor, sizeof(kReportDescriptor));
    return sizeof(kReportDescriptor);
  }
};
static SimPad pad;
static DemoInput demo;
static FrameStore input;

void setup() {
  pinMode(0, INPUT_PULLUP);
  USB.productName("SimLink USB Joystick");
  hid.begin();
  USB.begin();
}
void loop() {
  const uint64_t now = esp_timer_get_time();
  uint16_t channels[8];
  demo.sample(digitalRead(0) == LOW, millis(), channels);
  input.submit(channels, 8, now, now);
  const JoystickReport report = input.read(esp_timer_get_time());
  if (hid.ready()) hid.SendReport(kReportId, &report, sizeof(report), 5);
  delay(2);
}
