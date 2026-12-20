# StickS3 ENV Pro

A standalone environmental dashboard for the M5Stack StickS3 and Unit ENV Pro (BME688). Plug the sensor into Grove Port A and read temperature (°F), relative humidity (%), barometric pressure (inHg) and gas resistance on the 240 × 135 display. Both versions work without a network or an account.

## Screen previews

These UIFlow previews use example data. The native firmware adds battery and estimated draw charts and uses Button B for sleep.

| Live readings | Temperature | Humidity |
| --- | --- | --- |
| ![Four current readings](docs/screenshots/02_envpro_overview.png) | ![Temperature](docs/screenshots/03_temp_chart.png) | ![Humidity](docs/screenshots/05_humidity_chart.png) |
| **Pressure** | **Gas resistance** | **Motion and level** |
| ![Pressure](docs/screenshots/06_pressure_chart.png) | ![Gas resistance](docs/screenshots/04_gas_chart.png) | ![Motion](docs/screenshots/01_sticks3_imu.png) |

Each chart shows the latest reading and the high and low over its last 120 successful samples. Points are evenly spaced by sample, so the elapsed time varies with sleep and sensor availability. History resets on restart. Gas resistance is measured in kΩ. It takes additional calibration to infer air quality.

## Choose an install

| | Native Arduino firmware | UIFlow 2 app |
| --- | --- | --- |
| Best for | Dedicated monitor | Keeping the UIFlow app launcher |
| Tap A | Next screen | Next screen |
| Double tap A | Previous screen | Advance twice |
| Hold A | Same as a tap | Exit dashboard |
| Tap B | Sleep | Rotate 180° |
| Hold B | Sleep | Sleep |
| Wake | Either button | Either button |
| Orientation | Automatic | Manual |
| Display timeout | 15 seconds | 30 seconds |
| Sampling | 5 seconds awake, 60 seconds asleep | 2 seconds awake or asleep |
| Gas heater | Every 15 seconds while awake | Managed by the UIFlow driver |

### Native firmware

Flashing replaces the firmware on the device. Back up any local files first. Connect the StickS3 by USB and run these commands from the project folder.

```bash
./manage-v2.sh setup
./manage-v2.sh compile
./manage-v2.sh flash
```

Use `PORT=/dev/ttyACM1 ./manage-v2.sh flash` to select a different serial port. Run `./manage-v2.sh monitor` to check sensor startup and read errors. The sketch lives in [firmware/dashboard](firmware/dashboard). The estimated draw chart uses battery voltage and approximate current for the device, display and heater. It shows zero battery draw while charging.

### UIFlow 2

Start with UIFlow 2 firmware for StickS3. Install [uv](https://docs.astral.sh/uv/) on the computer and connect the StickS3 over USB.

```bash
uv sync
./manage.sh detect
./manage.sh run         # Try the dashboard in RAM
./manage.sh deploy-app  # Install in the UIFlow app list
```

For automatic startup, back up any existing main.py, then run `./manage.sh deploy` and `./manage.sh set-boot-direct`. Use `./manage.sh set-boot-menu` to return to the launcher.

## Sensor troubleshooting

If the display says **SENSOR OFFLINE**, check the Grove cable and Port A. The dashboard retries on the next poll. Both builds enable Grove power and check addresses 0x77 and 0x76 on SDA GPIO 9 and SCL GPIO 10. Motion and battery readings remain available while the external sensor is disconnected.

## Local checks

Run `uv run python tools/test_dashboard.py` to check UIFlow display bounds, navigation, reconnection and history. Run `uv run python tools/render_screenshots.py` to regenerate the previews. The renderer uses the M5GFX font when installed in ~/Arduino/libraries and falls back to Pillow's default font.

## License

[GNU General Public License v3.0](LICENSE)
