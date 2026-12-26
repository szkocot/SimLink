#!/bin/sh
# Validate the actual component's compile-time USB-only contract, not hardware.
set -eu
cd "$(dirname "$0")/.."
base=native/components/simlink_hid
preprocess() {
  "${CXX:-c++}" -std=c++17 -E -Itests/host_stubs -I"$base/include" -I"$base" -ISimLinkHID \
    -DCONFIG_IDF_TARGET_ESP32S3=1 -DCONFIG_ESP_CONSOLE_NONE=1 \
    -DCONFIG_ESP_CONSOLE_SECONDARY_NONE=1 -DCONFIG_TINYUSB_HID_COUNT=1 \
    "$@" "$base/simlink_hid.cpp"
}
preprocess >/dev/null
# esp_tinyusb's actual headers normalize disabled Kconfig switches to 0.
preprocess -DCONFIG_TINYUSB_CDC_ENABLED=0 -DCONFIG_TINYUSB_CDC_COUNT=0 \
  -DCONFIG_TINYUSB_MSC_ENABLED=0 -DCONFIG_TINYUSB_DFU_MODE_DFU=0 \
  -DCONFIG_TINYUSB_DFU_MODE_DFU_RUNTIME=0 -DCONFIG_TINYUSB_NET_MODE_ECM_RNDIS=0 \
  -DCONFIG_TINYUSB_NET_MODE_NCM=0 -DCONFIG_TINYUSB_BTH_ENABLED=0 >/dev/null
reject() {
  if preprocess "$@" >/dev/null 2>&1; then
    printf 'Unsafe USB configuration was accepted: %s\n' "$*" >&2
    exit 1
  fi
}
reject -UCONFIG_ESP_CONSOLE_NONE
reject -UCONFIG_ESP_CONSOLE_SECONDARY_NONE
reject -DCONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=1
reject -DCONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG=1
reject -DCONFIG_ESP_CONSOLE_USB_CDC=1
reject -DCONFIG_TINYUSB_CDC_ENABLED=1
reject -DCONFIG_TINYUSB_CDC_COUNT=1
reject -DCONFIG_TINYUSB_MSC_ENABLED=1
reject -UCONFIG_TINYUSB_HID_COUNT -DCONFIG_TINYUSB_HID_COUNT=2
reject -DCONFIG_TINYUSB_VENDOR_COUNT=1
reject -DCONFIG_TINYUSB_MIDI_COUNT=1
reject -DCONFIG_TINYUSB_DFU_MODE_DFU=1
reject -DCONFIG_TINYUSB_DFU_MODE_DFU_RUNTIME=1
reject -DCONFIG_TINYUSB_NET_MODE_ECM_RNDIS=1
reject -DCONFIG_TINYUSB_NET_MODE_NCM=1
reject -DCONFIG_TINYUSB_BTH_ENABLED=1
printf 'USB configuration: composite/console conflict builds rejected.\n'
