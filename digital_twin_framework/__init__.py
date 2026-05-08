"""
Digital Twin Framework
A modular framework for reading and processing sensor data.
"""

__version__ = "1.0.0"
__author__ = "Digital Twin Team"

from digital_twin_framework.sensors import (
    DS18B20Reader,
)
from digital_twin_framework.processors import EMAFilter, MultiSeriesEMAFilter
from digital_twin_framework.utils import LoggerSetup

__all__ = [
    "DS18B20Reader",
    "EMAFilter",
    "MultiSeriesEMAFilter",
    "LoggerSetup",
]
