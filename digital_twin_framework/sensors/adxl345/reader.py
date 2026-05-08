"""
ADXL345 Accelerometer Reader with high-pass filtering and RMS output.
"""
import json
import math
import time
from collections import deque
from datetime import datetime
from typing import Dict, Any, Optional

import board
import adafruit_adxl34x

from digital_twin_framework.sensors.common import SensorBase
from digital_twin_framework.config.settings import ADXL345_CONFIG


class ADXL345Reader(SensorBase):
    """Reader for the ADXL345 accelerometer sensor."""

    def __init__(
        self,
        sensor_id: str = ADXL345_CONFIG["sensor_id"],
        alpha: float = ADXL345_CONFIG.get("alpha", 0.8),
        buffer_size: int = ADXL345_CONFIG.get("buffer_size", 100),
    ):
        super().__init__(sensor_id=sensor_id, sensor_type="adxl345", unit="m/s^2")
        self.alpha = alpha
        self.buffer_size = buffer_size
        self.x_history = deque(maxlen=buffer_size)
        self.y_history = deque(maxlen=buffer_size)
        self.z_history = deque(maxlen=buffer_size)
        self.vib_history = deque(maxlen=buffer_size)
        self.grav_x = 0.0
        self.grav_y = 0.0
        self.grav_z = 0.0
        self.accelerometer = None

    def initialize(self) -> bool:
        """Initialize the ADXL345 accelerometer sensor."""
        try:
            i2c = board.I2C()
            self.accelerometer = adafruit_adxl34x.ADXL345(i2c)

            # Seed gravity estimate with initial sample
            x, y, z = self.accelerometer.acceleration
            self.grav_x, self.grav_y, self.grav_z = x, y, z
            self.is_initialized = True
            return True
        except Exception as exc:
            # print(f"Failed to initialize ADXL345: {exc}")
            self.is_initialized = False
            return False

    def _highpass_vibration(self, raw_x: float, raw_y: float, raw_z: float) -> Dict[str, float]:
        """High-pass filter using gravity low-pass estimate."""
        self.grav_x = (self.alpha * self.grav_x) + ((1 - self.alpha) * raw_x)
        self.grav_y = (self.alpha * self.grav_y) + ((1 - self.alpha) * raw_y)
        self.grav_z = (self.alpha * self.grav_z) + ((1 - self.alpha) * raw_z)

        vib_x = raw_x - self.grav_x
        vib_y = raw_y - self.grav_y
        vib_z = raw_z - self.grav_z

        return {"x": vib_x, "y": vib_y, "z": vib_z}

    def read_raw(self) -> Optional[Dict[str, Any]]:
        """Read raw accelerometer data and compute vibration magnitude."""
        if not self.is_initialized or self.accelerometer is None:
            # print("ADXL345 not initialized")
            return None

        raw_x, raw_y, raw_z = self.accelerometer.acceleration
        vib = self._highpass_vibration(raw_x, raw_y, raw_z)

        mag = math.sqrt(vib["x"] ** 2 + vib["y"] ** 2 + vib["z"] ** 2)

        self.x_history.append(raw_x)
        self.y_history.append(raw_y)
        self.z_history.append(raw_z)
        self.vib_history.append(mag)

        return_value_test = {
            "type":"vibration",
            "timestamp": datetime.now().isoformat(),
            "raw": {"x": raw_x, "y": raw_y, "z": raw_z},
            "vibration": vib,
            "magnitude": mag,
        }

        with open("adxl345_test_output.json", "w") as f:
            
            json.dump(return_value_test, f, indent=4)

        return return_value_test

    def read(self) -> Optional[Dict[str, Any]]:
        """Collect 100 x/y/z values and return one bundle w/ RMS per call."""
        if not self.is_initialized or self.accelerometer is None:
            return None

        self.x_history.clear()
        self.y_history.clear()
        self.z_history.clear()
        self.vib_history.clear()

        for _ in range(self.buffer_size):
            measurement = self.read_raw()
            if measurement is None:
                return None
            time.sleep(0.01)  # ~100Hz capture rate

        x_list = list(self.x_history)
        y_list = list(self.y_history)
        z_list = list(self.z_history)
        vib_list = list(self.vib_history)

        rms = math.sqrt(sum(v * v for v in vib_list) / len(vib_list)) if vib_list else 0.0

        return {
            "sensor_id": self.sensor_id,
            "type": "vibration",
            "timestamp": datetime.now().isoformat(),
            "root_mean_square": rms,
            "x_values": x_list,
            "y_values": y_list,
            "z_values": z_list,
            "vibration_history": vib_list,
            "unit": self.unit,
        }

    def shutdown(self) -> None:
        """Shutdown accelerometer resources."""
        self.is_initialized = False
        self.accelerometer = None
