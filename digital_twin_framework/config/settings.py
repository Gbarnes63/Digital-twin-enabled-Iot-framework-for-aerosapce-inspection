"""
Configuration settings for the Digital Twin Framework.
"""

import os
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).parent.parent

# DS18B20 Temperature Sensor Configuration
DS18B20_CONFIG = {
    "sensor_path": "/sys/bus/w1/devices",  # Base path for 1-wire devices
    "sensor_id": "28-*",  # Pattern for DS18B20 sensors
    "sample_interval": 1.0,  # Sampling interval in seconds
    "max_retries": 3,  # Maximum retry attempts on read failure
    "retry_delay": 0.1,  # Delay between retries in seconds
}

# EMA Filter Configuration
EMA_CONFIG = {
    "alpha": 0.7,  # Smoothing factor (0.0-1.0, lower = more smoothing)
    "window_size": 5,  # Number of historical samples to consider
}

# Arducam QR Code Sensor Configuration
ARDUCAM_CONFIG = {
    "sensor_id": "Arducam-b0250-imx477-hq",  # Sensor identifier
    "camera_index": 0,  # OpenCV camera index
    "flask_host": "0.0.0.0",  # Flask server host
    "flask_port": 5003,# Flask server port
    "frame_width": 720,  # Camera frame width
    "frame_height": 1080,  # Camera frame height
}

# ADXL345 Accelerometer Sensor Configuration
ADXL345_CONFIG = {
    "sensor_id": "adxl345-accel",
    "alpha": 0.8,
    "buffer_size": 100,
}


# Logging Configuration
LOGGING_CONFIG = {
    "level": "INFO",
    "log_dir": str(PROJECT_ROOT / "logs"),
    "max_bytes": 10485760,  # 10MB
    "backup_count": 5,
}
