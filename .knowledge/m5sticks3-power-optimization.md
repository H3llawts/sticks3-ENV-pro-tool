---
type: architecture
title: M5StickS3 Thermal & Battery Optimization Invariants
description: Architectural guidelines and hardware power invariants for running M5StickS3 cool and battery-efficiently.
tags: [m5sticks3, power, thermal, esp32s3, battery]
timestamp: 2026-09-17
---

# M5StickS3 Thermal & Battery Optimization Invariants

## Overview
The M5StickS3 incorporates an ESP32-S3 dual-core MCU, M5PM1 PMIC, ES8311 audio codec, ST7789 display, and BMI270 IMU in an enclosed form factor with a 200 mAh LiPo battery. To prevent chip heating and rapid battery drain, strict peripheral management is required.

## Key Invariants & Power Traps

1. **Audio Codec (ES8311) & Speaker PA**:
   - `M5Unified` initializes `internal_spk` and `internal_mic` to `true` by default.
   - This powers on the ES8311 DAC and activates the speaker amplifier on the M5PM1 PMIC (`bitOn(m5pm1_i2c_addr, 0x11, 0b00001000)`), drawing 20–30 mA continuously.
   - **Rule**: Explicitly set `cfg.internal_spk = false;` and `cfg.internal_mic = false;` in `M5.config()` when audio is not actively needed, followed by `M5.Speaker.end();` and `M5.Mic.end();`.

2. **Grove 5V Power vs. GPIO 4**:
   - On the older M5StickC Plus 2 (ESP32-PICO-V3-02), GPIO 4 controlled the 5V boost regulator.
   - On M5StickS3, the 5V boost converter is managed exclusively via I2C by the M5PM1 PMIC through `M5.Power.setExtOutput(true)`.
   - GPIO 4 on StickS3 is Hat2 Pin 4. Never drive GPIO 4 HIGH as a boost enable.

3. **Native sampling and display**
   - The CPU runs at 80 MHz. The display sleeps after 15 seconds of inactivity.
   - Temperature, humidity and pressure sample every 5 seconds while awake and every 60 seconds during display sleep.
   - The gas heater runs only while awake, at most once every 15 seconds.
   - Battery draw is a rough load estimate based on voltage, screen state and heater use. Charging samples show zero estimated battery draw.
