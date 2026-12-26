"""Check expected HID entry points and known excluded APIs in the native ELF.

This is a symbol-level regression check, not proof of hardware behavior or that
arbitrary code cannot access peripherals. ESP ROM absolute aliases are ignored.
"""
import argparse
import re
import shutil
import subprocess

REQUIRED = {
    'simlink_hid_start', 'simlink_hid_submit_partial', 'simlink_hid_disconnect',
    'tud_hid_descriptor_report_cb', 'tud_hid_get_report_cb', 'tud_hid_set_report_cb',
    'tud_hid_n_report',
}
EXCLUDED_PREFIXES = (
    'esp_wifi_', 'esp_bt_', 'esp_ble_', 'esp_bluedroid_', 'esp_ota_',
    'usb_serial_jtag_driver_', 'tud_cdc_', 'tud_msc_', 'tud_midi_',
    'tud_vendor_', 'tud_dfu_', 'tud_network_', 'httpd_', 'ledc_',
)


def check_symbols(output):
    # GNU nm's default format: address type symbol. T/t and W/w represent
    # linked code; A/a are absolute symbols (including the chip's ROM aliases).
    addresses = re.findall(r'^[ \t]*[0-9a-fA-F]+[ \t]+([TtWw])[ \t]+(\S+)[ \t]*$', output, re.MULTILINE)
    symbols = {name for _, name in addresses}
    missing = sorted(REQUIRED - symbols)
    # IDF reads the running app partition even without any OTA update path.
    # TinyUSB also links a weak empty vendor callback when no vendor class is enabled.
    forbidden = sorted({name for kind, name in addresses
                        if name.startswith(EXCLUDED_PREFIXES)
                        and name != 'esp_ota_get_running_partition'
                        and not (kind == 'W' and name == 'tud_vendor_control_xfer_cb')})
    return ([f'Missing required entry point: {name}' for name in missing] +
            [f'Excluded API linked: {name}' for name in forbidden])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf')
    parser.add_argument('--nm', default=shutil.which('xtensa-esp32s3-elf-nm') or
                        shutil.which('xtensa-esp-elf-nm') or 'xtensa-esp32s3-elf-nm',
                        help='ESP-IDF nm executable (activate the ESP-IDF environment first)')
    args = parser.parse_args()
    result = subprocess.run([args.nm, '--defined-only', args.elf], check=True,
                            stdout=subprocess.PIPE, text=True)
    issues = check_symbols(result.stdout)
    if issues:
        raise SystemExit('\n'.join(issues))
    print('ELF: required USB HID entry points present; no excluded linked API symbols found.')


if __name__ == '__main__':
    main()
