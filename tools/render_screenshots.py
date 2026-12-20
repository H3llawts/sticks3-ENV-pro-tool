"""Exercise the UIFlow display code on a 240 x 135 Pillow canvas."""
import math
from pathlib import Path
import re
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = Path.home() / "Arduino/libraries/M5GFX/src/lgfx/Fonts/glcdfont.h"


def rgb(color):
    return (color >> 16, color >> 8 & 255, color & 255)


class Display:
    def __init__(self):
        self.image = Image.new("RGB", (240, 135))
        self.draw = ImageDraw.Draw(self.image)
        self.font = None
        if FONT.exists():
            data = FONT.read_text().split("PROGMEM = {")[1]
            self.font = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", data))

    def fillScreen(self, color):
        self.fillRect(0, 0, 240, 135, color)

    def fillRect(self, x, y, w, h, color):
        self.draw.rectangle((x, y, x+w-1, y+h-1), fill=rgb(color))

    def fillRoundRect(self, x, y, w, h, r, color):
        self.draw.rounded_rectangle((x, y, x+w-1, y+h-1), r, fill=rgb(color))

    def drawRect(self, x, y, w, h, color):
        self.draw.rectangle((x, y, x+w-1, y+h-1), outline=rgb(color))

    def drawCircle(self, x, y, r, color):
        self.draw.ellipse((x-r, y-r, x+r, y+r), outline=rgb(color))

    def fillCircle(self, x, y, r, color):
        self.draw.ellipse((x-r, y-r, x+r, y+r), fill=rgb(color))

    def drawLine(self, x, y, x2, y2, color):
        self.draw.line((x, y, x2, y2), fill=rgb(color))

    def setTextColor(self, color, background):
        self.color = color

    def setTextSize(self, size):
        self.size = size

    def drawString(self, text, x, y):
        size = self.size
        assert 0 <= x <= 240 - 6*size*len(text) and 0 <= y <= 135 - 8*size, text
        for char in text:
            if self.font:
                start = ord(char)*5
                for col, bits in enumerate(self.font[start:start+5]):
                    for row in range(8):
                        if bits & (1 << row):
                            self.fillRect(x+col*size, y+row*size, size, size, self.color)
            else:
                font = ImageFont.load_default(size=8*size)
                self.draw.text((x, y), char, font=font, fill=rgb(self.color), anchor="lt")
            x += size*6


def dashboard(display):
    modules = {"M5": SimpleNamespace(Display=display), "unit": SimpleNamespace(),
               "machine": SimpleNamespace(Pin=None, SoftI2C=None)}
    with patch.dict(sys.modules, modules):
        return runpy.run_path(str(ROOT / "src/main.py"))["SensorHistoryApp"]()


def render():
    display = Display()
    app = dashboard(display)
    app.env_connected = True
    app.bat_level = 84
    app.vbat = 3980
    app.accel = (.21, -.34, .92)
    app.gyro = (3, -1, 0)
    for history, base, amplitude, period in (
        (app.history_temp, 23.4, .7, 13), (app.history_hum, 48, 2, 17),
        (app.history_press, 1012, 2, 24), (app.history_gas, 52, 12, 10)
    ):
        for i in range(120):
            history.append(base + amplitude * (math.sin(i/period) + .22*math.sin(i/3) + .07*math.cos(i)))
    for view, name in enumerate(("02_envpro_overview", "03_temp_chart", "05_humidity_chart",
                                 "06_pressure_chart", "04_gas_chart", "01_sticks3_imu")):
        app.current_view = view
        app.needs_full_redraw = True
        app.update_display()
        display.image.save(ROOT / "docs/screenshots" / (name + ".png"))


if __name__ == "__main__":
    render()
