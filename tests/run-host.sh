#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for source in tests/test_axes.cpp tests/test_input.cpp tests/test_partial.cpp tests/test_demo.cpp tests/test_layout.cpp; do
  "${CXX:-c++}" -std=c++17 -Wall -Wextra -Wpedantic -Werror "$source" -o "$tmp/test"
  "$tmp/test"
done
base=native/components/simlink_hid
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror -Itests/host_stubs -I"$base/include" \
  -c tests/test_c_producer.c -o "$tmp/producer.o"
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Wpedantic -Werror -pthread \
  -Itests/host_stubs -I"$base/include" -I"$base" -ISimLinkHID \
  tests/test_c_bridge.cpp "$base/input.cpp" "$tmp/producer.o" -o "$tmp/bridge"
"$tmp/bridge"
"${CXX:-c++}" -std=c++17 -Wall -Wextra -Wpedantic -Werror -pthread \
  -DCONFIG_IDF_TARGET_ESP32S3=1 -DCONFIG_ESP_CONSOLE_NONE=1 \
  -DCONFIG_ESP_CONSOLE_SECONDARY_NONE=1 -DCONFIG_TINYUSB_HID_COUNT=1 \
  -Itests/host_stubs -I"$base/include" -I"$base" -ISimLinkHID \
  tests/test_usb_adapter.cpp "$base/input.cpp" "$base/simlink_hid.cpp" -o "$tmp/usb"
"$tmp/usb"
tests/check_usb_config.sh
printf 'All host C/C++ suites passed.\n'
