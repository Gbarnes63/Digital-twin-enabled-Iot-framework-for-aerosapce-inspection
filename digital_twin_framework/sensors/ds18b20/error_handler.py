"""DS18B20 error handling: retry logic, validation, and error reporting."""

import logging
import time
from typing import Optional, Callable, Any
from enum import Enum


logger = logging.getLogger(__name__)


class DS18B20Error(Exception):
    """Base exception for DS18B20 sensor errors."""
    pass


class SensorNotFoundError(DS18B20Error):
    """Raised when DS18B20 sensor is not found."""
    pass


class ReadError(DS18B20Error):
    """Raised when sensor read operation fails."""
    pass


class InvalidReadError(DS18B20Error):
    """Raised when sensor read returns invalid data."""
    pass


class ErrorType(Enum):
    """Types of errors that can occur during sensor operations."""
    SENSOR_NOT_FOUND = "sensor_not_found"
    FILE_NOT_FOUND = "file_not_found"
    READ_FAILED = "read_failed"
    INVALID_DATA = "invalid_data"
    TIMEOUT = "timeout"
    CRC_ERROR = "crc_error"
    PERMISSION_DENIED = "permission_denied"
    UNKNOWN = "unknown"


class ErrorHandler:
    """Handles errors and retries for DS18B20 sensor operations with exponential backoff."""

    def __init__(
        self,
        max_retries: int = 3,
        retry_delay: float = 0.1,
        backoff_factor: float = 2.0,
    ):
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.backoff_factor = backoff_factor
        self.error_history = []
    
    def retry_operation(
        self,
        operation: Callable[[], Any],
        operation_name: str = "operation",
    ) -> Optional[Any]:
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
                    f"{self.max_retries + 1}: {error_type.value} - {str(e)}"
                )
                
                self._record_error(error_type, str(e))
                
                # Don't retry if this is a permanent error
                if self._is_permanent_error(error_type):
                    logger.error(
                        f"Permanent error detected: {error_type.value}. "
                        f"Aborting retries."
                    )
                    raise
                
                # Wait before retrying (except on last attempt)
                if attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= self.backoff_factor
        
        # All retries exhausted
        logger.error(
            f"All {self.max_retries + 1} attempts failed for {operation_name}"
        )
        raise ReadError(
            f"Failed to read sensor after {self.max_retries + 1} attempts"
        ) from last_exception
    
    def validate_reading(self, value: Optional[float]) -> bool:
        if value is None:
            logger.warning("Received None value from sensor")
            return False
        
        # DS18B20 typically operates in range -55°C to 125°C
        if not isinstance(value, (int, float)):
            logger.error(f"Invalid value type: {type(value)}")
            return False
        
        if value < -55 or value > 125:
            logger.warning(
                f"Temperature reading {value}°C outside typical range "
                f"[-55°C, 125°C]"
            )
            return False
        
        return True
    
    def parse_sensor_output(self, raw_output: str) -> Optional[float]:
        """Parse temperature from /sys/bus/w1/devices w1_slave file output."""
        try:
            lines = raw_output.strip().split("\n")
            
            if len(lines) < 2:
                raise InvalidReadError("Incomplete sensor output")
            
            # Check CRC on first line
            first_line = lines[0]
            if "YES" not in first_line and "crc" in first_line:
                logger.warning("CRC check failed on sensor read")
                self._record_error(
                    ErrorType.CRC_ERROR,
                    "CRC validation failed"
                )
                raise InvalidReadError("CRC validation failed")
            
            # Parse temperature from second line
            second_line = lines[1]
            if "t=" not in second_line:
                raise InvalidReadError("Temperature value not found in output")
            
            temp_str = second_line.split("t=")[1].strip()
            temp_raw = int(temp_str)
            
            # Convert from raw value (in thousandths of a degree)
            temperature = temp_raw / 1000.0
            
            return temperature
            
        except (IndexError, ValueError, AttributeError) as e:
            raise InvalidReadError(f"Failed to parse sensor output: {str(e)}")
    
    def _classify_error(self, exception: Exception) -> ErrorType:
        """Classify an error to determine if it's retryable."""
        error_str = str(exception).lower()
        
        if isinstance(exception, FileNotFoundError):
            return ErrorType.FILE_NOT_FOUND
        elif isinstance(exception, PermissionError):
            return ErrorType.PERMISSION_DENIED
        elif isinstance(exception, InvalidReadError):
            return ErrorType.INVALID_DATA
        elif isinstance(exception, ReadError):
            return ErrorType.READ_FAILED
        elif "crc" in error_str:
            return ErrorType.CRC_ERROR
        elif "timeout" in error_str:
            return ErrorType.TIMEOUT
        elif "not found" in error_str:
            return ErrorType.SENSOR_NOT_FOUND
        
        return ErrorType.UNKNOWN
    
    def _is_permanent_error(self, error_type: ErrorType) -> bool:
        """Determine if an error is permanent (not retryable)."""
        permanent_errors = {
            ErrorType.SENSOR_NOT_FOUND,
            ErrorType.PERMISSION_DENIED,
        }
        return error_type in permanent_errors
    
    def _record_error(self, error_type: ErrorType, message: str) -> None:
        """Record error for diagnostics and monitoring."""
        error_record = {
            "timestamp": time.time(),
            "type": error_type.value,
            "message": message,
        }
        self.error_history.append(error_record)
        
        # keep last 100 errors
        if len(self.error_history) > 100:
            self.error_history = self.error_history[-100:]
    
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
            "last_error": self.error_history[-1],
        }
