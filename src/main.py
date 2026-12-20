"""StickS3 ENV Pro dashboard for UIFlow 2.

A cycles overview, four history charts and motion. Hold A to exit.
B flips the screen. Hold B to sleep. Either button wakes the display.
"""

import time
import M5
from M5 import Display
from machine import Pin, SoftI2C
import unit

BLACK = 0x08131E
PANEL = 0x132638
GRID = 0x284459
MUTED = 0xA1BBCE
WHITE = 0xF1F7FF
RED = 0xFF796E
GREEN = 0x56E6B5
CYAN = 0x59CCFF
ORANGE = 0xFF996E
COLORS = (GREEN, ORANGE, CYAN, GREEN, 0xC6A1FF, CYAN)
TITLES = ("ENV PRO", "TEMPERATURE", "HUMIDITY", "PRESSURE", "GAS RESISTANCE", "MOTION")
UNITS = ("F", "%", "inHg", "kOhm")

DEFAULT_BRIGHTNESS = 127
AUTO_SLEEP_MS      = 30000   # 30 seconds inactivity turns screen off
UPDATE_INTERVAL_MS = 2000    # 2 seconds sensor interval
MAX_HISTORY_POINTS = 120     # 120 points @ 2s = 4 minutes of history

VIEW_OVERVIEW = 0
VIEW_STICKS3 = 5
NUM_VIEWS = len(TITLES)


def format_reading(index, raw):
    # History uses the driver's original units so chart scaling stays consistent.
    if index == 0:
        return "%.1f" % (raw * 1.8 + 32)
    if index == 2:
        return "%.2f" % (raw / 33.8638866667)
    return "%.1f" % raw


def label(x, y, text, color=WHITE, size=1, background=BLACK):
    Display.setTextSize(size)
    Display.setTextColor(color, background)
    Display.drawString(text, x, y)


class SensorHistoryApp:
    def __init__(self):
        self.current_view = VIEW_OVERVIEW
        self.rotation = 1           # 1: Landscape, 3: Inverted Landscape (180 deg)
        self.display_on = True
        self.needs_full_redraw = True

        # Stick S3 internal readings
        self.accel = [0.0, 0.0, 0.0]
        self.gyro = [0.0, 0.0, 0.0]
        self.vbat = 0
        self.bat_level = 0
        self.is_charging = False

        # ENV Pro live readings
        self.temp_c = 0.0
        self.humidity = 0.0
        self.pressure = 0.0
        self.gas_res = 0.0

        # Time-series history buffers (ring buffers)
        self.history_temp = []
        self.history_hum = []
        self.history_press = []
        self.history_gas = []

        self.env_sensor = None
        self.env_connected = False
        self.i2c = None

        self.last_sensor_sample_ms = 0
        self.last_activity_ms = 0
        self.running = True

    def init_hardware(self):
        M5.begin()
        Display.setRotation(self.rotation)
        Display.setBrightness(DEFAULT_BRIGHTNESS)
        Display.fillScreen(BLACK)

        # Splash screen
        Display.setTextColor(CYAN, BLACK)
        Display.setTextSize(2)
        Display.drawString("StickS3 + ENV", 25, 30)
        Display.setTextColor(MUTED, BLACK)
        Display.setTextSize(1)
        Display.drawString("Initializing 6-View Dashboard...", 15, 70)

        # Keep Grove 5V enabled continuously for background polling
        try:
            M5.Power.setExtOutput(True)
        except Exception:
            pass
        time.sleep(0.3)

        # Initialize ENV Pro via isolated SoftI2C
        try:
            self.i2c = SoftI2C(
                sda=Pin(9, Pin.IN, Pin.PULL_UP),
                scl=Pin(10, Pin.IN, Pin.PULL_UP),
                freq=100000
            )
        except Exception as e:
            print(f"ENV Pro init error: {e}")

        self.last_activity_ms = time.ticks_ms()
        self.last_sensor_sample_ms = time.ticks_ms() - UPDATE_INTERVAL_MS
        self.needs_full_redraw = True

    def sleep_display(self):
        if not self.display_on:
            return
        Display.setBrightness(0)
        self.display_on = False
        print("Screen OFF (Background sensor polling continues)")

    def wake_display(self):
        if self.display_on:
            self.last_activity_ms = time.ticks_ms()
            return
        Display.setBrightness(DEFAULT_BRIGHTNESS)
        self.display_on = True
        self.last_activity_ms = time.ticks_ms()
        self.needs_full_redraw = True
        print("Screen ON (Display refreshed)")

    def step_view(self):
        self.current_view = (self.current_view + 1) % NUM_VIEWS
        self.needs_full_redraw = True
        self.last_activity_ms = time.ticks_ms()

    def toggle_rotation(self):
        self.rotation = 3 if self.rotation == 1 else 1
        Display.setRotation(self.rotation)
        self.needs_full_redraw = True
        self.last_activity_ms = time.ticks_ms()

    def poll_sensors(self):
        # 1. IMU (BMI270)
        try:
            self.accel = M5.Imu.getAccel()
            self.gyro = M5.Imu.getGyro()
        except Exception:
            pass

        # 2. Battery & Power (PMIC)
        try:
            self.vbat = M5.Power.getBatteryVoltage()
            self.bat_level = M5.Power.getBatteryLevel()
            self.is_charging = M5.Power.isCharging()
        except Exception:
            pass

        # 3. ENV Pro (BME688)
        try:
            if not self.env_connected:
                if not self.i2c:
                    return
                addresses = self.i2c.scan()
                if 0x77 not in addresses and 0x76 not in addresses:
                    return
                address = 0x77 if 0x77 in addresses else 0x76
                self.env_sensor = unit.ENVPROUnit(self.i2c, address)
                self.env_connected = True
                self.needs_full_redraw = True
            self.temp_c = self.env_sensor.get_temperature()
            self.humidity = self.env_sensor.get_humidity()
            self.pressure = self.env_sensor.get_pressure()
            self.gas_res = self.env_sensor.get_gas_resistance()

            # Append to history buffers
            self.history_temp.append(self.temp_c)
            self.history_hum.append(self.humidity)
            self.history_press.append(self.pressure)
            self.history_gas.append(self.gas_res)

            # Cap buffers at MAX_HISTORY_POINTS
            if len(self.history_temp) > MAX_HISTORY_POINTS:
                self.history_temp.pop(0)
                self.history_hum.pop(0)
                self.history_press.pop(0)
                self.history_gas.pop(0)

        except Exception as e:
            print(f"ENV read error: {e}")

            self.env_connected = False
            self.needs_full_redraw = True

    def draw_frame(self):
        view = self.current_view
        accent = COLORS[view]
        if self.needs_full_redraw:
            Display.fillScreen(BLACK)
            for i in range(3):
                Display.fillRect(6 + i*4, 11 - i*3, 2, 4 + i*3, accent)
            label(24, 6, TITLES[view])
            label(6, 124, "A NEXT", MUTED)
            label(198, 124, "B FLIP", MUTED)
            for i in range(NUM_VIEWS):
                Display.fillRoundRect(73 + i*16, 126, 12, 4, 2, accent if i == view else GRID)

        status = ("+ " if self.is_charging else "") + str(self.bat_level) + "%"
        Display.fillRect(160, 4, 76, 12, BLACK)
        label(209 - len(status)*6, 6, status)
        Display.drawRect(214, 5, 19, 10, MUTED)
        Display.fillRect(233, 8, 2, 4, MUTED)
        width = max(0, min(100, self.bat_level)) * 15 // 100
        if width:
            Display.fillRect(216, 7, width, 6, GREEN if self.bat_level >= 20 else RED)

    def draw_overview(self, histories):
        for i, data in enumerate(histories):
            x, y = 4 + (i % 2)*118, 21 + (i // 2)*50
            color = COLORS[i+1]
            if self.needs_full_redraw:
                Display.fillRoundRect(x, y, 114, 46, 6, PANEL)
                Display.fillRoundRect(x+6, y+8, 3, 30, 1, color)
                label(x+15, y+7, "RESISTANCE" if i == 3 else TITLES[i+1], color, 1, PANEL)
                label(x+108-len(UNITS[i])*6, y+29, UNITS[i], MUTED, 1, PANEL)
            value = format_reading(i, data[-1]) if data else "--"
            Display.fillRect(x+15, y+21, 93 - len(UNITS[i])*6, 18, PANEL)
            size = 2 if len(value)*12 <= 93-len(UNITS[i])*6 else 1
            label(x+15, y+22, value, WHITE, size, PANEL)

    def draw_chart(self, data):
        if not data:
            label(48, 62, "Waiting for first sample", MUTED)
            return
        color = COLORS[self.current_view]
        low, high = min(data), max(data)
        index = self.current_view - 1
        value = format_reading(index, data[-1])
        size = 3 if len(value) <= 6 else 2
        Display.fillRect(0, 21, 240, 33, BLACK)
        label(6, 26, value, WHITE, size)
        label(11 + len(value)*6*size, 39, UNITS[index], color)
        label(166, 26, "HI %8s" % format_reading(index, high), MUTED)
        label(166, 40, "LO %8s" % format_reading(index, low), MUTED)
        Display.fillRoundRect(4, 55, 232, 63, 6, PANEL)
        for y in (64, 86, 108):
            Display.drawLine(10, y, 229, y, GRID)
        scale = 44 / max(1, high-low)
        mid = (low+high)/2
        for i, sample in enumerate(data):
            x = 229 if len(data) == 1 else 10 + 219*i//(len(data)-1)
            y = 86 - round((sample-mid)*scale)
            if i:
                Display.drawLine(px, py, x, y, color)
                Display.drawLine(px, py+1, x, y+1, color)
            px, py = x, y
        Display.fillCircle(px, py, 3, WHITE)

    def draw_motion(self):
        Display.fillRoundRect(4, 21, 143, 96, 6, PANEL)
        label(12, 29, "   ACCEL g   GYRO d/s", MUTED, 1, PANEL)
        for i in range(3):
            row = "%s   %+6.2f    %+6.0f" % ("XYZ"[i], self.accel[i], self.gyro[i])
            label(12, 46 + 15*i, row, WHITE, 1, PANEL)
        state = "CHARGING" if self.is_charging else "BATTERY"
        label(12, 100, "%.2f V  %s" % (self.vbat/1000, state), GREEN, 1, PANEL)
        Display.fillCircle(193, 72, 34, BLACK)
        Display.drawCircle(193, 72, 34, GRID)
        Display.drawCircle(193, 72, 12, GRID)
        Display.drawLine(155, 72, 231, 72, GRID)
        Display.drawLine(193, 34, 193, 110, GRID)
        ax, ay = self.accel[0], self.accel[1]
        tilt = (ax*ax + ay*ay)**0.5
        scale = (28 if self.rotation == 1 else -28) / max(1, tilt)
        Display.fillCircle(193+int(ay*scale), 72-int(ax*scale), 5, GREEN if tilt < .1 else ORANGE)

    def update_display(self):
        if not self.display_on:
            return
        self.draw_frame()
        histories = (self.history_temp, self.history_hum, self.history_press, self.history_gas)
        if self.current_view == VIEW_STICKS3:
            self.draw_motion()
        elif not self.env_connected:
            label(30, 43, "SENSOR OFFLINE", ORANGE, 2)
            label(30, 73, "Check Grove A cable. Retrying...", MUTED)
        elif self.current_view == VIEW_OVERVIEW:
            self.draw_overview(histories)
        else:
            self.draw_chart(histories[self.current_view-1])
        self.needs_full_redraw = False

    def run(self):
        self.init_hardware()

        try:
            while self.running:
                M5.update()
                now_ms = time.ticks_ms()

                btn_a_pressed = M5.BtnA.wasPressed()
                btn_a_hold    = M5.BtnA.wasHold()
                btn_b_pressed = M5.BtnB.wasPressed()
                btn_b_hold    = M5.BtnB.wasHold()

                # --- Exit to UIFlow2 Menu (Hold Front Button A for 2.5s) ---
                if btn_a_hold and self.display_on:
                    print("Exiting app back to UIFlow 2 menu...")
                    Display.fillScreen(BLACK)
                    Display.setTextColor(WHITE, BLACK)
                    label(20, 50, "Returning to menu...")
                    time.sleep(0.5)
                    self.running = False
                    break

                # --- Handle Wakeup from Sleep ---
                if not self.display_on:
                    if btn_a_pressed or btn_b_pressed:
                        self.wake_display()
                        time.sleep_ms(50)

                else:
                    # Inactivity Auto-Sleep Check (30 seconds)
                    if time.ticks_diff(now_ms, self.last_activity_ms) >= AUTO_SLEEP_MS:
                        self.sleep_display()

                    # Manual Sleep Toggle (Hold Side Button B for > 1s)
                    elif btn_b_hold:
                        self.sleep_display()

                    # Front Button A: Step through Views
                    elif btn_a_pressed:
                        self.step_view()

                    # Side Button B: Toggle 180 deg screen flip
                    elif btn_b_pressed:
                        self.toggle_rotation()

                # --- 2-Second Periodic Sensor Update & Polling ---
                if time.ticks_diff(now_ms, self.last_sensor_sample_ms) >= UPDATE_INTERVAL_MS:
                    self.poll_sensors()
                    self.last_sensor_sample_ms = now_ms

                    self.update_display()
                elif self.needs_full_redraw and self.display_on:
                    self.update_display()

                time.sleep_ms(20)

        finally:
            print("Restoring portrait display orientation (rotation 0)...")
            try:
                Display.setRotation(0)
                Display.setBrightness(DEFAULT_BRIGHTNESS)
                Display.fillScreen(BLACK)
            except Exception:
                pass

if __name__ == "__main__":
    app = SensorHistoryApp()
    app.run()
