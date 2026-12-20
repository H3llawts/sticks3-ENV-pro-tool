#include "bme688_sensor.h"
#include "display_ui.h"
// Hardware & UI instances
BME688Sensor bme;
DisplayUI ui;

// Timers & Intervals for Power Efficiency
unsigned long lastSensorPoll = 0;
unsigned long lastActivityTime = 0;
unsigned long lastImuPoll = 0;
unsigned long lastGasPoll = 0;

const unsigned long SENSOR_INTERVAL_ACTIVE = 5000;   // 5s when display is ON (smooth UI)
const unsigned long SENSOR_INTERVAL_SLEEP  = 60000;  // 60s when display is OFF (battery saver)
const unsigned long GAS_INTERVAL           = 15000;  // 15s gas heater interval when display is ON
const unsigned long IMU_INTERVAL           = 100;    // 100ms fast IMU polling for auto-orientation
const unsigned long AUTO_SLEEP_TIMEOUT     = 15000;  // 15s fast auto-sleep
const unsigned long DOUBLE_CLICK_TIME      = 280;    // 280ms window for double tap detection
// Double-click navigation timer (Button A)
unsigned long lastBtnAPressTime = 0;
bool pendingBtnASingleClick = false;

void setup() {
  // Downclock ESP32-S3 from 240 MHz to 80 MHz for power efficiency and cool operation
  setCpuFrequencyMhz(80);
  Serial.begin(115200);

  // 1. Initialize M5 hardware with unused high-power peripherals disabled
  auto cfg = M5.config();
  cfg.internal_spk = false; // Disable ES8311 audio DAC & speaker amplifier (eliminates continuous idle heat)
  cfg.internal_mic = false; // Disable microphone I2S peripheral
  cfg.output_power = true;  // Power Grove port 5V via M5PM1 PMIC
  M5.begin(cfg);

  // Ensure audio speaker/mic peripherals and analog amplifiers are dormant
  M5.Speaker.end();
  M5.Mic.end();

  // 2. Power on Grove 5V boost converter via M5PM1 PMIC
  M5.Power.setExtOutput(true);
  delay(100);

  // 3. Initialize Display UI
  ui.init();
  lastActivityTime = millis();
  lastSensorPoll = lastActivityTime - SENSOR_INTERVAL_ACTIVE;
  lastGasPoll = lastActivityTime - GAS_INTERVAL;
}

void pollSensors(unsigned long now) {
  lastSensorPoll = now;
  ui.batLevel = M5.Power.getBatteryLevel();
  ui.vbat = M5.Power.getBatteryVoltage();
  ui.isCharging = M5.Power.isCharging();

  bool heat = ui.displayOn && now - lastGasPoll >= GAS_INTERVAL;
  ui.online = bme.read(heat);
  if (ui.online) {
    ui.series[0].add(bme.temperature);
    ui.series[1].add(bme.humidity);
    ui.series[2].add(bme.pressure);
    if (heat) {
      lastGasPoll = now;
      if (bme.gasResistance > 0) ui.series[3].add(bme.gasResistance);
    }
  }

  // Estimated battery draw from base load, display and gas heater duty.
  float current = 22 + (ui.displayOn ? 17 : 0) + (heat ? 1 : 0);
  ui.series[4].add(ui.batLevel);
  ui.series[5].add(ui.isCharging ? 0 : ui.vbat * current / 1000);
}

void loop() {
  M5.update();
  unsigned long now = millis();
  bool a = M5.BtnA.wasPressed();
  bool b = M5.BtnB.wasPressed();
  bool redraw = false;
  if (a || b) lastActivityTime = now;
  if (!ui.displayOn) {
    if (a || b) {
      ui.wakeDisplay();
      redraw = true;
    }
  } else if (b || now - lastActivityTime >= AUTO_SLEEP_TIMEOUT) {
    pendingBtnASingleClick = false;
    ui.sleepDisplay();
  } else {
    if (pendingBtnASingleClick && now - lastBtnAPressTime >= DOUBLE_CLICK_TIME) {
      pendingBtnASingleClick = false;
      ui.step(1);
      redraw = true;
    }
    if (a) {
      if (pendingBtnASingleClick) {
        ui.step(-1);
        redraw = true;
      }
      pendingBtnASingleClick = !pendingBtnASingleClick;
      lastBtnAPressTime = now;
    }
  }

  if (ui.displayOn && now - lastImuPoll >= IMU_INTERVAL) {
    lastImuPoll = now;
    M5.Imu.getAccel(&ui.ax, &ui.ay, &ui.az);
    M5.Imu.getGyro(&ui.gx, &ui.gy, &ui.gz);
    if (fabsf(ui.az) < 0.85f && fabsf(ui.ax) > 0.35f) {
      int rotation = ui.ax > 0 ? 1 : 3;
      if (ui.rotation != rotation) {
        ui.rotation = rotation;
        M5.Display.setRotation(rotation);
        redraw = true;
      }
    }
    if (ui.currentView == VIEW_MOTION) redraw = true;
  }

  if (now - lastSensorPoll >= (ui.displayOn ? SENSOR_INTERVAL_ACTIVE : SENSOR_INTERVAL_SLEEP)) {
    pollSensors(now);
    redraw = true;
  }
  if (redraw && ui.displayOn) ui.updateDisplay();
  delay(ui.displayOn ? 20 : 100);
}
