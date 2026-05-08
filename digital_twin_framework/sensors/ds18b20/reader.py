"""DS18B20 temperature sensor reader via /sys/bus/w1/devices."""

import logging
import glob
import time
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
import json

from digital_twin_framework.config.settings import DS18B20_CONFIG


logger = logging.getLogger(__name__)


@dataclass
class SensorReading:
    """Data class representing a sensor reading."""
    timestamp: datetime
    value: float
    unit: str
    sensor_id: str
    metadata: Optional[Dict[str, Any]] = None


    def to_json(self) -> str:
        """Serialize the reading to a JSON string.

        Ensures `timestamp` is converted to ISO format.
        """
        # Normalize unit for MQTT/published payloads
        unit = (self.unit or "").strip()
        unit_lower = unit.lower()
        if unit_lower in {"°c", "c", "celsius", "celcius"}:
            normalized_unit = "celsius"
        else:
            normalized_unit = unit_lower or ""

        payload = {
            "timestamp": self.timestamp.isoformat() if hasattr(self.timestamp, 'isoformat') else str(self.timestamp),
            "value": self.value,
            "unit": normalized_unit,
            "sensor_id": self.sensor_id,
            "metadata": self.metadata or 'testdata',
        }
        return json.dumps(payload)


class ErrorType(Enum):
    """Types of errors for DS18B20 sensor."""
    SENSOR_NOT_FOUND = "sensor_not_found"
    FILE_NOT_FOUND = "file_not_found"
    READ_FAILED = "read_failed"
    INVALID_DATA = "invalid_data"
    TIMEOUT = "timeout"
    CRC_ERROR = "crc_error"
    PERMISSION_DENIED = "permission_denied"
    UNKNOWN = "unknown"


class DS18B20Error(Exception):
    """Base exception for DS18B20 sensor errors."""
    pass


class DS18B20Reader:
    """DS18B20 temperature sensor reader via the Linux 1-Wire kernel module."""

    def __init__(
        self,
        sensor_path: Optional[str] = None,
        sensor_id: Optional[str] = None,
        max_retries: int = 3,
        retry_delay: float = 0.1,
    ):
        self.sensor_path = sensor_path or DS18B20_CONFIG["sensor_path"]
        self.sensor_pattern = sensor_id or DS18B20_CONFIG["sensor_id"]
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.backoff_factor = 2.0
        
        self.device_path = None
        self.w1_slave_file = None
        self.is_initialized = False
        self.error_history = []
    
    def initialize(self) -> bool:
        """Locate and verify the DS18B20 sensor device."""
        try:
            # Find sensor device
            self.device_path = self._find_sensor_device()
            if not self.device_path:
                logger.error(f"No DS18B20 sensor found matching: {self.sensor_pattern}")
                return False
            
            logger.info(f"Found DS18B20 sensor at: {self.device_path}")
            
            # Construct path to w1_slave file
            self.w1_slave_file = Path(self.device_path) / "w1_slave"
            
            # Verify file exists
            if not self.w1_slave_file.exists():
                logger.error(f"w1_slave file not found at {self.w1_slave_file}")
                return False
            
            # Test read
            try:
                test_read = self._read_raw()
                if test_read is None:
                    logger.error("Test read returned None")
                    return False
                
                logger.info(f"Test read successful: {test_read}°C")
                self.is_initialized = True
                return True
            except Exception as e:
                logger.error(f"Test read failed: {str(e)}")
                return False
        
        except Exception as e:
            logger.error(f"Initialization failed: {str(e)}")
            return False
    
    def read(self) -> Optional[SensorReading]:
        """Read temperature with retry logic."""
        try:
            temperature = self._retry_operation(self._read_raw, "temperature_read")
            
            if temperature is None:
                return None
            
            reading = SensorReading(
                timestamp=datetime.now(),
                value=temperature,
                unit="celcius",
                sensor_id=self.sensor_pattern,
                metadata={"device_path": str(self.device_path)},
            )
            
            logger.debug(f"Successfully read temperature: {temperature}°C")
            return reading
        
        except Exception as e:
            logger.error(f"Failed to read temperature: {str(e)}")
            return None
    
    def shutdown(self) -> None:
        """Clean up sensor resources."""
        self.is_initialized = False
        logger.info("DS18B20 sensor shutdown")
    
    def get_error_summary(self) -> dict:
        """Get summary of recent errors."""
        if not self.error_history:
            return {}
        
        error_counts = {}
        for error in self.error_history:
            error_type = error["type"]
            error_counts[error_type] = error_counts.get(error_type, 0) + 1
        
        return {
            "total_errors": len(self.error_history),
            "error_types": error_counts,
            "last_error": self.error_history[-1] if self.error_history else None,
        }

    def get_status(self) -> Dict[str, Any]:
        """Return a brief status summary for the sensor.

        This is used by higher-level pipelines to inspect sensor health
        without assuming internal attributes.
        """
        status = {
            "initialized": bool(self.is_initialized),
            "device_path": str(self.device_path) if self.device_path else None,
            "w1_slave_exists": bool(self.w1_slave_file and self.w1_slave_file.exists()),
            "recent_errors": self.get_error_summary(),
        }
        return status
    
    def _read_raw(self) -> Optional[float]:
        """Read raw temperature without retries."""
        if not self.w1_slave_file:
            raise DS18B20Error("Sensor not initialized")
        
        try:
            with open(self.w1_slave_file, "r") as f:
                raw_output = f.read()
            
            temperature = self._parse_sensor_output(raw_output)
            
            if not self._validate_reading(temperature):
                raise DS18B20Error(f"Validation failed: {temperature}°C")
            
            return temperature
        
        except FileNotFoundError as e:
            logger.error(f"w1_slave file not found: {self.w1_slave_file}")
            raise
        except PermissionError as e:
            logger.error(f"Permission denied reading {self.w1_slave_file}")
            raise
        except Exception as e:
            logger.error(f"Failed to read raw temperature: {str(e)}")
            raise DS18B20Error(f"Read operation failed: {str(e)}") from e
    
    def _retry_operation(self, operation, operation_name: str) -> Optional[Any]:
        """Execute operation with retry logic and exponential backoff."""
        last_exception = None
        delay = self.retry_delay
        
        for attempt in range(self.max_retries + 1):
            try:
                result = operation()
                
                if attempt > 0:
                    logger.info(
                        f"Successfully recovered {operation_name} on "
                        f"attempt {attempt + 1}/{self.max_retries + 1}"
                    )
                
                return result
            
            except Exception as e:
                last_exception = e
                error_type = self._classify_error(e)
                
                logger.warning(
                    f"Error on {operation_name} attempt {attempt + 1}/"
                    f"{self.max_retries + 1}: {error_type.value}"
                )
                
                self._record_error(error_type, str(e))
                
                # Don't retry permanent errors
                if self._is_permanent_error(error_type):
                    logger.error(f"Permanent error: {error_type.value}")
                    raise
                
                # Wait before retrying
                if attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= self.backoff_factor
        
        logger.error(f"All {self.max_retries + 1} attempts failed")
        raise DS18B20Error(f"Failed after {self.max_retries + 1} attempts") from last_exception
    
    def _parse_sensor_output(self, raw_output: str) -> Optional[float]:
        """Parse temperature from sensor output."""
        try:
            lines = raw_output.strip().split("\n")
            
            if len(lines) < 2:
                raise DS18B20Error("Incomplete sensor output")
            
            # Check CRC on first line
            first_line = lines[0]
            if "YES" not in first_line and "crc" in first_line:
                logger.warning("CRC check failed")
                self._record_error(ErrorType.CRC_ERROR, "CRC validation failed")
                raise DS18B20Error("CRC validation failed")
            
            # Parse temperature from second line
            second_line = lines[1]
            if "t=" not in second_line:
                raise DS18B20Error("Temperature value not found")
            
            temp_str = second_line.split("t=")[1].strip()
            temp_raw = int(temp_str)
            
            # Convert from raw value (in thousandths of a degree)
            temperature = temp_raw / 1000.0
            
            return temperature
        
        except (IndexError, ValueError, AttributeError) as e:
            raise DS18B20Error(f"Failed to parse sensor output: {str(e)}")
    
    def _validate_reading(self, value: Optional[float]) -> bool:
        """Validate a sensor reading."""
        if value is None:
            return False
        
        if not isinstance(value, (int, float)):
            return False
        
        # DS18B20 typical range: -55°C to 125°C
        if value < -55 or value > 125:
            logger.warning(f"Temperature {value}°C outside typical range")
            return False
        
        return True
    
    def _find_sensor_device(self) -> Optional[str]:
        """Find DS18B20 sensor device path using pattern matching."""
        try:
            search_pattern = f"{self.sensor_path}/{self.sensor_pattern}"
            logger.debug(f"Searching for sensor: {search_pattern}")
            
            devices = glob.glob(search_pattern)
            
            if not devices:
                return None
            
            device = devices[0]
            
            if not Path(device).is_dir():
                logger.error(f"Device path is not a directory: {device}")
                return None
            
            return device
        
        except Exception as e:
            logger.error(f"Error searching for sensor: {str(e)}")
            return None
    
    def _classify_error(self, exception: Exception) -> ErrorType:
        """Classify error type."""
        error_str = str(exception).lower()
        
        if isinstance(exception, FileNotFoundError):
            return ErrorType.FILE_NOT_FOUND
        elif isinstance(exception, PermissionError):
            return ErrorType.PERMISSION_DENIED
        elif "crc" in error_str:
            return ErrorType.CRC_ERROR
        elif "timeout" in error_str:
            return ErrorType.TIMEOUT
        elif "not found" in error_str:
            return ErrorType.SENSOR_NOT_FOUND
        
        return ErrorType.UNKNOWN
    
    def _is_permanent_error(self, error_type: ErrorType) -> bool:
        """Determine if error is permanent."""
        permanent_errors = {ErrorType.SENSOR_NOT_FOUND, ErrorType.PERMISSION_DENIED}
        return error_type in permanent_errors
    
    def _record_error(self, error_type: ErrorType, message: str) -> None:
        """Record error for diagnostics."""
        error_record = {
            "timestamp": time.time(),
            "type": error_type.value,
            "message": message,
        }
        self.error_history.append(error_record)
        
        # Keep only last 100 errors
        if len(self.error_history) > 100:
            self.error_history = self.error_history[-100:]
