"""Host-side regression checks for the UIFlow app, without a USB device."""
import time
import unittest
from unittest.mock import Mock, patch

from render_screenshots import Display, dashboard


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.display = Display()
        self.app = dashboard(self.display)

    def test_customary_readings(self):
        app = self.app
        app.env_connected = True
        app.history_temp = [0, 25]
        app.history_press = [1000, 1013.25]
        for view, expected in (
            (0, ["77.0", "F", "29.92", "inHg"]),
            (1, ["77.0", "F", "HI 77.0", "LO 32.0"]),
            (3, ["29.92", "inHg", "HI 29.92", "LO 29.53"]),
        ):
            app.current_view = view
            app.needs_full_redraw = True
            with patch.object(self.display, "drawString", wraps=self.display.drawString) as draw:
                app.update_display()
                labels = [" ".join(call.args[0].split()) for call in draw.call_args_list]
                for text in expected:
                    self.assertIn(text, labels)
        self.assertEqual(app.history_temp, [0, 25])
        self.assertEqual(app.history_press, [1000, 1013.25])

    def test_cycle(self):
        app = self.app
        app.env_connected = True
        app.bat_level = 100
        app.is_charging = True
        histories = [app.history_temp, app.history_hum, app.history_press, app.history_gas]
        for count in (0, 1, 120):
            for data, value in zip(histories, (-40.0, 100.0, 1013.2, 12345.6)):
                data[:] = [value]*count
            with patch.object(time, "ticks_ms", return_value=0, create=True):
                for view in range(6):
                    self.assertEqual(app.current_view, view)
                    app.update_display()
                    self.assertFalse(app.needs_full_redraw)
                    app.step_view()
                self.assertEqual(app.current_view, 0)

    def test_reconnect(self):
        app = self.app
        app.i2c = Mock()
        app.i2c.scan.side_effect = [[], [0x76], [0x77]]
        unit = app.poll_sensors.__globals__["unit"]
        unit.ENVPROUnit = Mock()
        sensor = unit.ENVPROUnit.return_value
        sensor.get_temperature.return_value = 23.5
        sensor.get_pressure.return_value = 1012.3
        sensor.get_humidity.return_value = 45
        sensor.get_gas_resistance.return_value = 48
        app.poll_sensors()
        self.assertFalse(app.env_connected)
        app.update_display()
        app.poll_sensors()
        unit.ENVPROUnit.assert_called_with(app.i2c, 0x76)
        self.assertTrue(app.needs_full_redraw)
        app.update_display()
        sensor.get_pressure.side_effect = OSError("test disconnect")
        app.poll_sensors()
        self.assertFalse(app.env_connected)
        self.assertEqual(app.history_temp, [23.5])
        app.update_display()
        sensor.get_pressure.side_effect = None
        app.display_on = False
        previous = self.display.image.tobytes()
        for _ in range(125):
            app.poll_sensors()
            app.update_display()
        unit.ENVPROUnit.assert_called_with(app.i2c, 0x77)
        self.assertEqual(len(app.history_temp), 120)
        self.assertEqual(self.display.image.tobytes(), previous)
        self.assertTrue(app.needs_full_redraw)


if __name__ == "__main__":
    unittest.main()
