"""A regression test for the native ELF's symbol-level USB-only check."""
import unittest
from check_native_elf import check_symbols

GOOD = """
420083e0 T simlink_hid_start
420087b8 T simlink_hid_disconnect
42008780 T simlink_hid_submit_partial
42008364 T tud_hid_descriptor_report_cb
42008374 T tud_hid_get_report_cb
42012694 T tud_hid_set_report_cb
420090a8 T tud_hid_n_report
42010a24 T usb_serial_jtag_hal_phy_set_external
42010878 T esp_ota_get_running_partition
420126cc W tud_vendor_control_xfer_cb
40005b50 A wifi_is_started
40005c40 A esp_wifi_init
"""

class Symbols(unittest.TestCase):
    def test_allowed_hid_and_rom_alias(self):
        self.assertEqual(check_symbols(GOOD), [])

    def test_missing_hid(self):
        self.assertTrue(check_symbols(GOOD.replace('simlink_hid_submit_partial', 'other_symbol')))

    def test_forbidden_linked_features(self):
        for name in ('esp_wifi_start', 'esp_bt_controller_enable', 'usb_serial_jtag_driver_install',
                     'tud_cdc_n_write', 'tud_msc_set_sense', 'httpd_start', 'esp_ota_begin',
                     'ledc_set_duty', 'tud_vendor_control_xfer_cb'):
            with self.subTest(name=name):
                self.assertTrue(check_symbols(GOOD + f'\n42010000 T {name}'))

if __name__ == '__main__':
    unittest.main()
