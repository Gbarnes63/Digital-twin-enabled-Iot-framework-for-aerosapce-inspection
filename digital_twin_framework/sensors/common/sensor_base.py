"""Abstract base class for all sensors in the Digital Twin Framework."""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime


@dataclass
class SensorReading:
    """Data class representing a sensor reading."""
    
    timestamp: datetime
    value: float
    unit: str
    sensor_id: str
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert reading to dictionary."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "value": self.value,
            "unit": self.unit,
            "sensor_id": self.sensor_id,
            "metadata": self.metadata or {},
        }


class SensorBase(ABC):
    """Abstract base class defining the interface all sensor implementations must follow."""

    def __init__(self, sensor_id: str, sensor_type: str, unit: str):
        self.sensor_id = sensor_id
        self.sensor_type = sensor_type
        self.unit = unit
        self.is_initialized = False
    
    @abstractmethod
    def initialize(self) -> bool:
        """Initialize and verify sensor accessibility."""
        pass

    @abstractmethod
    def read_raw(self) -> Optional[float]:
        """Read raw value from the sensor."""
        pass

    @abstractmethod
    def read(self) -> Optional[SensorReading]:
        """Read and process sensor value with error handling."""
        pass
    
    @abstractmethod
    def shutdown(self) -> None:
        """Clean up sensor resources."""
        pass
    
    def get_status(self) -> Dict[str, Any]:
        """Get sensor status information."""
        return {
            "sensor_id": self.sensor_id,
            "sensor_type": self.sensor_type,
            "unit": self.unit,
            "is_initialized": self.is_initialized,
        }
