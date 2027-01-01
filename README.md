# SimLink

A USB joystick for **WebFPV and Liftoff** on a standard **Seeed Studio XIAO ESP32-S3**. The goal is to use your own HelloRadio V12 Max (ExpressLRS 4.x, 2.4 GHz) as a wireless simulator controller, with one USB cable between the XIAO and the computer.

**Status:** the receiver firmware (see [`firmware/`](firmware/)) is an upstream base
[villimikko/esp32-s3-elrs-receiver v0.3.3](https://github.com/villimikko/esp32-s3-elrs-receiver/tree/a87959fc850a3b4f59d02d749c8057e003fb1e21)
plus the two local patches in [`firmware/patches/`](firmware/patches/) — no fork, the base is pins-able and the patches are applied on top. It has not been run on the radio yet; the old USB-only bench (`SimLinkHID/`, `native/`) is still in this repo.

**Never upload to a transmitter or aircraft.** Simulator output only: one input-only HID joystick, no keyboard, mouse or serial console.

## Firmware (receiver)

Base: `villimikko/esp32-s3-elrs-receiver` at `a87959f` (v0.3.3). Two patches on top:

| Patch | What it does |
| --- | --- |
| [`0001-upstream-pr1-joystick.patch`](firmware/patches/0001-upstream-pr1-joystick.patch) | Upstream PR #1 by kilrah: USB-OTG Composite (TinyUSB): CDC serial port with the same commands + HID joystick. `TXJOY 1` switches USB from Serial/JTAG to OTG. `TXBOOT` or opening the port at 1200 baud enters the bootloader. |
| [`0002-simlink-joystick-thermal.patch`](firmware/patches/0002-simlink-joystick-thermal.patch) | SimLink layout and thermal guard: 8 axes + 4 buttons (EdgeTX/ChiplessLRS layout: CH1..8 -> X, Y, Z, Rx, Ry, Rz, Slider, Dial; CH9..12 -> buttons 1..4), link lost = sticks mid, throttle and buttons low; joystick on by default (`TXJOY 0` off); `TXREBOOT` command; die temperature read once per second, warn from 60 °C, hard cut at 75 °C (neutral joystick + stop receive loop, latched until reset); one status line per second on CDC. |
| [`0003-simlink-dial-axis.patch`](firmware/patches/0003-simlink-dial-axis.patch) | CH8 uses the HID `Dial` usage (0x37) instead of a second `Slider` — macOS/Chrome drop the duplicate usage, so the 8th axis was invisible (7 axes reported). |

### Build

```sh
source ~/Projects/.simlink-idf/esp-idf/export.sh
git clone -b v0.3.3 https://github.com/villimikko/esp32-s3-elrs-receiver.git receiver-fw
cd receiver-fw
git apply ../patches/0001-upstream-pr1-joystick.patch ../patches/0002-simlink-joystick-thermal.patch ../patches/0003-simlink-dial-axis.patch
idf.py -C firmware -B ../build-joy -DIDF_TARGET=esp32s3 build
```

Host tests: `sh tests/run.sh` in the clone (after both patches: all pass).

### First flash (XIAO, standard, no camera)

Backup first (8 MB, esptool v5.7.0 from the IDF venv):

```sh
idf.py -p /dev/cu.usbmodemXXXX flash
# or the flash line idf.py prints, esptool version in ~/Projects/.simlink-idf/tools/python_env/idf6.2_py3.12_env/bin/python
```

Hold BOOT, tap RESET, release BOOT to enter the ROM downloader. After flashing the board enumerates as one USB device with two interfaces: a joystick (8 axes, 4 buttons, 0..2047) and a CDC serial port named `SimLink status`.

### Status line and temperature

Once per second on the CDC port (never blocks the joystick; dropped when the host is not reading):

```
TEMP_C 48 ELAPSED_S 123.4 TEMP_STATE OK TEMP_MAX_C 51 LQ 100 RSSI -42 RATE 3 CUT 0
```

- `TEMP_C`: die temperature, °C (internal sensor, not surface).
- `TEMP_STATE`: `OK` below 60 °C, `WARN` from 60 °C, `CUT` from 75 °C.
- `CUT 1`: the joystick is neutral and the receiver loop stopped; reset the board to recover.
- `LQ`, `RSSI`, `RATE`: link quality [%], signal [dBm], rate code.

Viewer: `python3 tools/temperature_viewer.py --serial /dev/cu.usbmodemXXXX` (local loopback page, pyserial).

Commands (same over CDC as over Serial/JTAG): `BIND <phrase>`, `BIND?`, `TXJOY 1|0`, `TXJOY?`, `TXBOOT`, `TXREBOOT`, `TXS`, `TXQUIT`.

Binding phrase: enter it in the local portal (`python3 tools/elrs_portal.py`), it is stored outside Git in `~/.config/simlink/elrs-binding.json`. Do not paste the phrase into chat, Git or command lines.

## Old USB-only bench

The Arduino sketch (`SimLinkHID/`) and the ESP-IDF native bench (`native/`) still work as the original BOOT-driven joystick tests (4 signed axes, 4 buttons, report ID 3). They do not receive ELRS. See [`docs/receiver-integration.md`](docs/receiver-integration.md) for the channel/HID contract of that bench, and `test-AB.html` for the offline browser A/B page.

## Tests

```sh
sh tests/run-host.sh              # C/C++17: axes, mapping, partial replay, HID callbacks, USB guards
python3 tests/test_browser.py     # headless Chromium; set CHROMIUM if needed
python3 tests/test_native_symbols.py
python3 tests/test_elrs_config.py
python3 tests/test_elrs_portal.py
node tests/test_portal_browser.mjs
python3 tests/test_temperature_viewer.py
```

The `.gitignore` in the repo was written by Dot and kept: it already excludes `.DS_Store`, builds and the local binding file.
