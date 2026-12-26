# SimLink

A USB joystick for **WebFPV and Liftoff** on a standard **Seeed Studio XIAO ESP32-S3**. The goal is to use your own HelloRadio V12 Max (ExpressLRS 4.x, 2.4 GHz) as a wireless simulator controller, with one USB cable between the XIAO and the computer.

**What works in software:** both firmware targets expose the same joystick layout, and the ESP-IDF component accepts timestamped complete or partial channel updates from C or C++. Each channel has independent freshness tracking. The included examples generate their input from the BOOT button. **Neither build receives ELRS yet.** They do not start a Wi-Fi connection, Bluetooth, a transmitter, a web server or physical control outputs. Do not flash either build to your radio.

| Try this | What you need | What it tells you |
| --- | --- | --- |
| [Offline A/B page](test-AB.html) with your existing gamepad | Computer and controller | Browser input mapping, axis/button coverage, and camera-measured switch-to-screen latency |
| [USB bench sketch](SimLinkHID/SimLinkHID.ino) | XIAO ESP32-S3, USB-C data cable | Four independent axes, four buttons and neutral behavior in your simulator |
| [Native ESP-IDF bench](native/) | Same S3 and USB cable | The production-style channel input and USB output in one program, still with synthetic input |
| [Direct radio integration](docs/receiver-integration.md) | Not a flashable target | What the upstream prototype demonstrates, what is missing and how to verify it |

## First USB test

1. Save any existing firmware/settings you need before flashing. Open the **entire** `SimLinkHID` sketch folder in Arduino IDE; keep its headers alongside the sketch. Install Espressif's **esp32 3.3.13** board package. Select **XIAO_ESP32S3**, **USB Mode → USB-OTG (TinyUSB)**, **USB CDC On Boot → Disabled**.
2. Connect the XIAO with a data-capable USB-C cable and upload the sketch. It should enumerate as a joystick rather than a serial port. To return to the ROM downloader, hold **BOOT**, press and release **RESET**, then release **BOOT**. Select the new port. Do not hold BOOT during reset for the joystick test.
3. Open `test-AB.html` in a Chromium-based browser. If a local file does not expose the Gamepad API, run `python3 -m http.server 8000 --bind 127.0.0.1` from the repository root and visit <http://127.0.0.1:8000/test-AB.html>. Focus the page and press a controller button. Select the right controller if several are connected.
4. Hold **BOOT after startup**. X, Y, Z and Rz sweep in turn, two seconds per axis; the corresponding button lights. Release the button: X/Y/Rz should center, Z should return to minimum and all buttons should release.
5. Check the same mapping in WebFPV or Liftoff. If the browser sees the joystick but the game does not, check the selected input device, manual mapping and Steam Input. Do not calibrate your actual radio against the synthetic sweep.

CLI equivalent for the Arduino build:

```sh
arduino-cli compile -b esp32:esp32:XIAO_ESP32S3:USBMode=default,CDCOnBoot=cdc SimLinkHID
```

## Set your ELRS binding phrase in the browser

The planned receive-only simulator target will require your **ExpressLRS binding phrase**, not a Wi-Fi password.

1. On macOS, double-click **SimLink Setup.app** in the project folder (keep the app in the checkout). It is a small unsigned local launcher that opens the setup page in your default browser. Alternatively, start the same browser portal with `python3 tools/elrs_portal.py` on macOS/Linux.
2. Enter the existing phrase from your own transmitter into the two masked fields and select **Save locally**. Both fields clear on submission. If they do not match, try again. No terminal input is required.
3. The portal closes itself after save or cancel, or after ten minutes if left open. It listens only on the current computer’s `127.0.0.1` address; internet access and an ESP32 board are not required.

The portal preserves your exact phrase and writes a private plaintext file outside the Git checkout (`~/.config/simlink/elrs-binding.json`, owner-only permissions). It does not display the saved value, use browser storage or place the phrase in a URL. Decline any browser password-manager offer to save it. Do not send the phrase in chat, add it to Git or pass it as a command-line argument.

**This is a computer-hosted setup portal, not an ESP32 Wi-Fi access point or working RF pairing.** The current USB-only firmware does not read the file, pair with a radio, or transmit/receive ELRS. The direct receiver remains experimental and unimplemented. See [binding configuration details](docs/receiver-integration.md#local-elrs-binding-configuration).

The hidden-prompt CLI (`python3 tools/elrs_config.py set` / `check`) remains an optional fallback.

## Native USB output

The [native project](native/) is a separate **ESP-IDF** target, not an Arduino sketch and not an RF receiver. It exposes one input-only HID joystick; the BOOT fixture calls the same C API that a paired receiver would call. No keyboard, mouse, serial console, servo, or motor interface is exposed by this target.

With the ESP-IDF environment active (reference revision [25fe69f9](https://github.com/espressif/esp-idf/commit/25fe69f946311abdaf9ad56591f25fedbc20ac98)):

```sh
cd native
idf.py set-target esp32s3
idf.py build
```

To test **only on the XIAO** when ready, run `idf.py -p <your-board-port> flash`. The output is USB HID, so a serial monitor is not part of this test. No ELF or binary is committed.

Both targets use report ID 3, four signed 16-bit axes and four button bits. CRSF channel order is AETR: CH1–4 → X/Y/Z/Rz, CH5–8 → buttons 1–4. Axis inputs 172/992/1811 map to −32767/0/+32767; a button activates above 1300. All four axes must have fresh observations; buttons expire independently. After a primary-input gap, the device cannot revive cached switch state. See [the input contract and limits](docs/receiver-integration.md).

## Compare two controllers, not two labels

The browser tool does not measure radio latency on its own. Use a phone to record a physical switch **and the screen** at the same height in the shot. Use the same switch, threshold, display, refresh rate and camera position; collect 30–50 trials per setup in alternating blocks. Enter frame differences for each group. The page reports median and nearest-rank P95; 240 fps resolves a single camera frame to about 4.17 ms. Browser polling and display scanout are part of the measurement.

Today you can compare **the radio’s own USB cable vs Bluetooth**. The A/B labels are editable; the input coverage check shows how many axes reached both endpoints and buttons reached pressed/released states since reset. Coverage is browser-observed and is not a calibration or latency measurement. The BOOT demo proves the XIAO mapping, **not ELRS latency**: don't compare BOOT timing against a radio switch and label the result ELRS. For a future matched ELRS test, use one of the primary four axes rather than a differently scheduled auxiliary channel. Repeat the test in the actual game before drawing conclusions.

## Tests

```sh
tests/run-host.sh              # C/C++17: mapping, partial replay, HID callbacks, USB guards
python3 tests/test_browser.py  # headless Chromium; set CHROMIUM if needed
python3 tests/test_native_symbols.py  # test the ELF checker
python3 tests/test_elrs_config.py  # synthetic local configuration tests
python3 tests/test_elrs_portal.py  # real loopback HTTP security and persistence tests
node tests/test_portal_browser.mjs  # actual Chromium portal interaction (Node.js 22+)
# After the native build, with the ESP-IDF environment active:
python3 tests/check_native_elf.py native/build/simlink_usb_bench.elf
```

Both the Arduino sketch (core 3.3.13) and the native USB bench (ESP-IDF 6.2 at the revision above) have been cross-compiled for ESP32-S3. The host suite covers mapping, partial observations, loss/recovery, BOOT fixture, HID descriptor, 10,000 synthetic C-ABI updates, real HID callbacks and poll loop against an emulated USB controller, and rejected USB configurations. The Chromium page test covers live inputs, coverage/reset, device changes and A/B statistics with synthetic gamepad data.

The ELF checker looks for expected HID entry points and known excluded linked APIs (networking, USB serial/composite functions, OTA updates and physical outputs). It is a regression check, not a proof of absent arbitrary peripheral access.

Host tests and firmware compilation are not evidence of physical USB enumeration, radio reception, simulator compatibility or end-to-end latency on this board. No dedicated ELRS receiver, second board or soldering is needed for either USB-only bench.
