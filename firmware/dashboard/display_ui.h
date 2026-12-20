#pragma once
#include <M5Unified.h>

constexpr int MAX_HISTORY = 120;
constexpr int VIEW_MOTION = 7;
constexpr int NUM_VIEWS = 8;

struct History {
  float values[MAX_HISTORY];
  int count = 0;
  void add(float value) {
    if (count == MAX_HISTORY) {
      memmove(values, values + 1, sizeof(float) * (MAX_HISTORY - 1));
      --count;
    }
    values[count++] = value;
  }
};

class DisplayUI {
  M5Canvas screen{&M5.Display};
  static constexpr uint32_t bg = 0x08131E, panel = 0x132638, grid = 0x284459;
  static constexpr uint32_t ink = 0xF1F7FF, muted = 0xA1BBCE, mint = 0x56E6B5;
  const char *titles[NUM_VIEWS] = {"ENV PRO", "TEMPERATURE", "HUMIDITY", "PRESSURE",
                                   "GAS RESISTANCE", "BATTERY", "EST. DRAW", "MOTION"};
  const char *units[6] = {"F", "%", "inHg", "kOhm", "%", "mW"};
  const uint32_t colors[NUM_VIEWS] = {mint, 0xFF996E, 0x59CCFF, mint, 0xC6A1FF,
                                     0xFAD16D, 0xFF87AC, 0x59CCFF};

  void label(int x, int y, const char *s, uint32_t color, int size = 1) {
    screen.setTextSize(size);
    screen.setTextColor(color);
    screen.drawString(s, x, y);
  }

  void frame() {
    screen.fillScreen(bg);
    uint32_t accent = colors[currentView];
    for (int i = 0; i < 3; ++i)
      screen.fillRect(6 + i * 4, 11 - i * 3, 2, 4 + i * 3, accent);
    label(24, 6, titles[currentView], ink);
    char status[20];
    snprintf(status, sizeof(status), "%s%d%%", isCharging ? "+ " : "", batLevel);
    label(209 - strlen(status) * 6, 6, status, ink);
    screen.drawRect(214, 5, 19, 10, muted);
    screen.fillRect(233, 8, 2, 4, muted);
    screen.fillRect(216, 7, constrain(batLevel, 0, 100) * 15 / 100, 6,
                    batLevel < 20 ? 0xFF796E : mint);
    label(6, 124, "A NEXT", muted);
    label(192, 124, "B SLEEP", muted);
    for (int i = 0; i < NUM_VIEWS; ++i)
      screen.fillRoundRect(73 + i * 12, 126, 9, 4, 2, i == currentView ? accent : grid);
  }

  // Keep the original history units for chart scaling. Convert only for display.
  static void formatReading(char *buf, size_t capacity, int index, float raw) {
    if (index == 0) raw = raw * 1.8f + 32;
    if (index == 2) raw /= 33.8638866667f;
    snprintf(buf, capacity, index == 2 ? "%.2f" : "%.1f", raw);
  }

  void overview() {
    for (int i = 0; i < 4; ++i) {
      int x = 4 + (i % 2) * 118, y = 21 + (i / 2) * 50;
      screen.fillRoundRect(x, y, 114, 46, 6, panel);
      uint32_t color = colors[i+1];
      screen.fillRoundRect(x+6, y+8, 3, 30, 1, color);
      label(x+15, y+7, i == 3 ? "RESISTANCE" : titles[i+1], color);
      History &h = series[i];
      char value[16] = "--";
      if (h.count) formatReading(value, sizeof(value), i, h.values[h.count-1]);
      label(x+15, y+22, value, ink, strlen(value)*12 + strlen(units[i])*6 > 93 ? 1 : 2);
      label(x+108-strlen(units[i])*6, y+29, units[i], muted);
    }
  }

  void chart(int i) {
    History &h = series[i];
    if (!h.count) {
      label(48, 62, "Waiting for first sample", muted);
      return;
    }
    float low = h.values[0], high = low;
    for (int j = 1; j < h.count; ++j) {
      low = fminf(low, h.values[j]);
      high = fmaxf(high, h.values[j]);
    }
    char buf[24];
    formatReading(buf, sizeof(buf), i, h.values[h.count-1]);
    int size = strlen(buf) > 6 ? 2 : 3;
    label(6, 26, buf, ink, size);
    label(11 + strlen(buf)*6*size, 39, units[i], colors[i+1]);
    char reading[16];
    formatReading(reading, sizeof(reading), i, high);
    snprintf(buf, sizeof(buf), "HI %8s", reading);
    label(166, 26, buf, muted);
    formatReading(reading, sizeof(reading), i, low);
    snprintf(buf, sizeof(buf), "LO %8s", reading);
    label(166, 40, buf, muted);
    screen.fillRoundRect(4, 55, 232, 63, 6, panel);
    for (int y = 64; y <= 108; y += 22)
      screen.drawLine(10, y, 229, y, grid);
    float span = fmaxf(1, high-low);
    int px = 0, py = 0;
    for (int j = 0; j < h.count; ++j) {
      int x = h.count == 1 ? 229 : 10 + 219*j/(h.count-1);
      int y = 86 - roundf((h.values[j] - (low+high)/2)*44/span);
      if (j) {
        screen.drawLine(px, py, x, y, colors[i+1]);
        screen.drawLine(px, py+1, x, y+1, colors[i+1]);
      }
      px = x;
      py = y;
    }
    screen.fillCircle(px, py, 3, ink);
  }

  void motion() {
    screen.fillRoundRect(4, 21, 143, 96, 6, panel);
    label(12, 29, "   ACCEL g   GYRO d/s", muted);
    float accel[] = {ax, ay, az}, gyro[] = {gx, gy, gz};
    char buf[32];
    for (int i = 0; i < 3; ++i) {
      snprintf(buf, sizeof(buf), "%c   %+6.2f    %+6.0f", 'X'+i, accel[i], gyro[i]);
      label(12, 46 + 15*i, buf, ink);
    }
    snprintf(buf, sizeof(buf), "%.2f V  %s", vbat/1000.0, isCharging ? "CHARGING" : "BATTERY");
    label(12, 100, buf, mint);
    screen.drawCircle(193, 72, 34, grid);
    screen.drawCircle(193, 72, 12, grid);
    screen.drawLine(155, 72, 231, 72, grid);
    screen.drawLine(193, 34, 193, 110, grid);
    float scale = (rotation == 1 ? 28 : -28) / fmaxf(1, hypotf(ax, ay));
    screen.fillCircle(193 + ay*scale, 72 - ax*scale, 5, hypotf(ax, ay) < .1f ? mint : colors[1]);
  }

public:
  int currentView = 0, rotation = 1;
  bool displayOn = true, online = false;
  float ax = 0, ay = 0, az = 0, gx = 0, gy = 0, gz = 0;
  int batLevel = 0, vbat = 0;
  bool isCharging = false;
  History series[6];

  void init() {
    M5.Display.setRotation(rotation);
    M5.Display.setBrightness(60);
    screen.createSprite(240, 135);
  }

  void step(int delta) { currentView = (currentView + delta + NUM_VIEWS) % NUM_VIEWS; }

  void sleepDisplay() {
    M5.Display.setBrightness(0);
    M5.Display.sleep();
    displayOn = false;
  }

  void wakeDisplay() {
    M5.Display.wakeup();
    M5.Display.setBrightness(60);
    displayOn = true;
  }

  void updateDisplay() {
    frame();
    if (!online && currentView <= 4) {
      label(30, 43, "SENSOR OFFLINE", colors[1], 2);
      label(30, 73, "Check Grove A cable. Retrying...", muted);
    } else if (currentView == 0) overview();
    else if (currentView == VIEW_MOTION) motion();
    else chart(currentView-1);
    screen.pushSprite(0, 0);
  }
};
