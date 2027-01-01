import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from temperature_viewer import parse_reading,parse_error,parse_status

class Reading(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_reading(b'TEMP_C 31.25 ELAPSED_S 2.0\r\n'), (31.25,2.0))
        self.assertEqual(parse_reading(b'TEMP_C -10.0 ELAPSED_S 0.0'), (-10.0,0.0))
    def test_invalid(self):
        for line in (b'TEMP_ERROR bad',b'TEMP_C nan ELAPSED_S 1',b'TEMP_C 126.0 ELAPSED_S 1',
                     b'TEMP_C 31.2 ELAPSED_S -1',b'TEMP_C 0 ELAPSED_S 0 trailing',b'\xff'):
            self.assertIsNone(parse_reading(line),line)

    def test_above_80_is_kept(self):
        # The receiver reports the die sensor up to the 75 C cut; a viewer capped at 80 C would freeze near it.
        self.assertEqual(parse_reading(b'TEMP_C 82.5 ELAPSED_S 10.0\n'), (82.5, 10.0))

    def test_device_error(self):
        self.assertEqual(parse_error(b"TEMP_ERROR invalid -1\n"), "Sensor error: invalid (-1)")
        self.assertIsNone(parse_error(b"TEMP_ERROR unexpected 10"))

    def test_status_line(self):
        line = b'TEMP_C 48 ELAPSED_S 123.4 TEMP_STATE OK TEMP_MAX_C 51 LQ 100 RSSI -42 RATE 3 CUT 0\n'
        self.assertEqual(parse_status(line), ('OK', 51, 100, -42, 3, False))
        self.assertEqual(parse_reading(line), (48.0, 123.4))
        line = b'TEMP_C 76 ELAPSED_S 900.0 TEMP_STATE CUT TEMP_MAX_C 76 LQ 0 RSSI -128 RATE 0 CUT 1'
        self.assertEqual(parse_status(line), ('CUT', 76, 0, -128, 0, True))
        # A bare thermal-fw line still parses as a reading and has no status fields.
        self.assertIsNone(parse_status(b'TEMP_C 31.25 ELAPSED_S 2.0\n'))
