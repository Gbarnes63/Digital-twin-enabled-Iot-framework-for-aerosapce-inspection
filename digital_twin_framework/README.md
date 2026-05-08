# Digital Twin Framework - Implementation Documentation

## Overview

The Digital Twin Framework is a modular, production-ready Python framework for reading and processing sensor data from industrial devices. The current implementation supports DS18B20 temperature sensors with robust error handling and data filtering, and Arducam QR code sensors with video streaming.

## Project Structure

```
digital_twin_framework/
├── __init__.py                 # Main package exports
├── main.py                     # Example integration and usage
├── requirements.txt            # Python dependencies
├── config/
│   ├── __init__.py
│   ├── settings.py            # Configuration settings
│   └── sensor_config.yaml      # Sensor definitions
├── sensors/
│   ├── __init__.py
│   ├── common/
│   │   ├── __init__.py
│   │   └── sensor_base.py      # Abstract sensor base class
│   ├── ds18b20/
│   │   ├── __init__.py
│   │   ├── reader.py           # DS18B20 sensor reader
│   │   └── error_handler.py    # Error handling & retry logic
│   └── arducam/
│       ├── __init__.py
│       └── reader.py           # Arducam QR code reader
│       └── __init__.py
├── processors/
│   ├── __init__.py
│   ├── calibration/
│   │   └── __init__.py
│   └── filtering/
│       ├── __init__.py
│       └── ema_filter.py       # EMA filter implementation
│   ├── __init__.py
│   ├── publisher.py
│   └── config/
│       └── mqtt_config.py
├── utils/
│   ├── __init__.py
│   └── logger.py               # Centralized logging
├── tests/
│   ├── __init__.py
│   ├── test_ds18b20.py         # DS18B20 tests
│   └── test_ema_filter.py      # EMA filter tests
├── docs/                       # Documentation
└── logs/                       # Log files
```

## Key Components

### 1. DS18B20 Temperature Sensor Reader

#### Features
- **No external library dependencies**: Reads directly from `/sys/bus/w1/devices/` filesystem
- **Robust error handling**: Automatic retry with exponential backoff
- **CRC validation**: Verifies sensor data integrity
- **Comprehensive logging**: Track all operations and errors
- **Thread-safe design** (foundation for future enhancements)

#### Error Handling Strategy
The error handler implements:
- **Retry logic**: Up to 3 attempts with exponential backoff (configurable)
- **Error classification**: Distinguishes between permanent and transient errors
- **Permanent errors**: PermissionError, SensorNotFoundError → fail immediately
- **Transient errors**: CRC failures, timeout → retry with delay
- **Error history**: Maintains last 100 errors for diagnostics

#### Error Types
```python
ErrorType.SENSOR_NOT_FOUND    # Sensor device not found
ErrorType.FILE_NOT_FOUND       # w1_slave file not readable
ErrorType.READ_FAILED          # General read failure
ErrorType.INVALID_DATA         # CRC or format failure
ErrorType.TIMEOUT              # Read timeout
ErrorType.CRC_ERROR            # CRC validation failed
ErrorType.PERMISSION_DENIED    # No read permission
ErrorType.UNKNOWN              # Unclassified error
```

#### Sensor Output Format
The DS18B20 outputs in this format:
```
01 2f 4b 46 ff ff 04 10 6e : crc=6e YES
d0 01 4b 46 ff ff 04 10 6e t=29000
```
- **First line**: 8 bytes + CRC with YES/NO validation
- **Second line**: 9 bytes + temperature in thousandths of a degree Celsius

#### Usage Example
```python
from digital_twin_framework.sensors.ds18b20 import DS18B20Reader

# Initialize sensor
sensor = DS18B20Reader(sensor_id="28-*")
if not sensor.initialize():
    print("Failed to initialize sensor")
    exit(1)

# Read temperature with automatic retry
reading = sensor.read()
if reading:
    print(f"Temperature: {reading.value}°C")
    print(f"Timestamp: {reading.timestamp}")
    
    # Check error history
    errors = sensor.get_error_summary()
    print(f"Error summary: {errors}")

# Cleanup
sensor.shutdown()
```

<!-- MS24P vibration sensor and MQTT publisher documentation removed -->

### 3. EMA (Exponential Moving Average) Filter

#### Features
- **Adjustable smoothing**: Alpha factor (0.0-1.0) controls responsiveness
- **History tracking**: Maintains window of historical samples
- **Statistics**: Real-time mean, min, max, range calculations
- **Multi-series support**: Filter multiple sensor streams independently
- **Lightweight**: No external dependencies

#### EMA Formula
$$EMA_t = \alpha \cdot x_t + (1 - \alpha) \cdot EMA_{t-1}$$

Where:
- $\alpha$ (alpha) is the smoothing factor (0 < $\alpha$ ≤ 1)
- Higher $\alpha$ = more responsive to recent changes
- Lower $\alpha$ = more smoothing effect

#### Alpha Guidelines
| Alpha | Responsiveness | Use Case |
|-------|---|---|
| 0.1 | Very smooth | Noise reduction, industrial sensors |
| 0.3 | **Moderate** | Default, balanced smoothing |
| 0.5 | Normal | General filtering |
| 0.7 | Responsive | Fast-changing sensors |
| 0.9 | Very responsive | Minimal smoothing |

#### Usage Example
```python
from digital_twin_framework.processors.filtering import EMAFilter

# Initialize filter with α=0.3
filter = EMAFilter(alpha=0.3, window_size=5)

# Apply filtering to temperature readings
readings = [20.5, 21.2, 20.8, 22.1, 21.5]
for temp in readings:
    filtered_temp = filter.filter(temp)
    print(f"Raw: {temp}°C, Filtered: {filtered_temp:.2f}°C")

# Get statistics
stats = filter.get_statistics()
print(f"Mean: {stats['mean']:.2f}°C")
print(f"Range: {stats['range']:.2f}°C")
```

#### Multi-Series Example
```python
from digital_twin_framework.processors.filtering import MultiSeriesEMAFilter

# Filter multiple sensors
multi_filter = MultiSeriesEMAFilter(alpha=0.3)

multi_filter.add_series("sensor_1")
multi_filter.add_series("sensor_2")

# Process readings
temp1 = multi_filter.filter("sensor_1", 20.5)
temp2 = multi_filter.filter("sensor_2", 25.3)

# Get all values
values = multi_filter.get_all_values()
```

### 3. Sensor Base Class

Abstract base class defining the interface for all sensors:

```python
class SensorBase(ABC):
    @abstractmethod
    def initialize(self) -> bool:
        """Initialize and verify sensor."""
        
    @abstractmethod
    def read_raw(self) -> Optional[float]:
        """Read raw sensor value."""
        
    @abstractmethod
    def read(self) -> Optional[SensorReading]:
        """Read with error handling."""
        
    @abstractmethod
    def shutdown(self) -> None:
        """Clean up resources."""
```

All sensors must implement these methods and follow the interface contract.

### 4. Logging System

Centralized logging with:
- **File rotation**: Automatic log rotation at 10MB
- **Multiple handlers**: Console + file logging
- **Configurable levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL
- **Formatted output**: Timestamp, logger name, level, message

#### Configuration
```python
# config/settings.py
LOGGING_CONFIG = {
    "level": "INFO",
    "log_dir": "logs/",
    "max_bytes": 10485760,  # 10MB
    "backup_count": 5,
}
```

#### Usage
```python
from digital_twin_framework.utils import LoggerSetup

logger = LoggerSetup.configure("my_module")
logger.info("Module initialized")
logger.error("An error occurred", exc_info=True)
```

## Configuration

### Sensor Configuration (sensor_config.yaml)
```yaml
sensors:
  temperature:
    - type: "ds18b20"
      name: "Temperature Sensor 1"
      device_path: "/sys/bus/w1/devices/28-0000d0a0"
      enabled: true
      sampling_rate: 1.0
      ema_enabled: true
      ema_alpha: 0.3
```

### Settings (config/settings.py)
```python
DS18B20_CONFIG = {
    "sensor_path": "/sys/bus/w1/devices",
    "sensor_id": "28-*",
    "sample_interval": 1.0,
    "max_retries": 3,
    "retry_delay": 0.1,
}

EMA_CONFIG = {
    "alpha": 0.3,
    "window_size": 5,
}
```

## Complete Integration Example
```python
#!/usr/bin/env python3
"""
Complete example: Monitor temperature sensor with EMA filtering.
"""

from digital_twin_framework.utils import LoggerSetup
from digital_twin_framework.sensors.ds18b20 import DS18B20Reader
from digital_twin_framework.processors.filtering import EMAFilter
import time

logger = LoggerSetup.configure("equipment_monitor")

# Initialize sensor
temp_sensor = DS18B20Reader(sensor_id="28-*")
temp_filter = EMAFilter(alpha=0.3)

if not temp_sensor.initialize():
    logger.error("Sensor initialization failed")
    exit(1)

# Monitoring loop
logger.info("Temperature monitoring started")
for i in range(100):
    # Read temperature
    temp_reading = temp_sensor.read()
    if temp_reading:
        filtered_temp = temp_filter.filter(temp_reading.value)
        logger.info(f"Temperature: {filtered_temp:.1f}°C")
        logger.warning(f"⚠️  Abnormal vibration: {vib_reading.value:.2f}Hz")
    else:
        logger.info("✓ Normal vibration")
    
    time.sleep(1)

temp_sensor.shutdown()
vib_sensor.shutdown()
```

## Previous Complete Integration Example

```python
#!/usr/bin/env python3
"""
Complete example: Read DS18B20 temperature and apply EMA filtering.
"""

from digital_twin_framework.utils import LoggerSetup
from digital_twin_framework.sensors.ds18b20 import DS18B20Reader
from digital_twin_framework.processors.filtering import EMAFilter
from digital_twin_framework.config.settings import DS18B20_CONFIG, EMA_CONFIG
import time

logger = LoggerSetup.configure("temperature_monitor")

# Initialize sensor
sensor = DS18B20Reader(
    sensor_id=DS18B20_CONFIG["sensor_id"],
    max_retries=DS18B20_CONFIG["max_retries"],
)

if not sensor.initialize():
    logger.error("Sensor initialization failed")
    exit(1)

# Initialize filter
filter = EMAFilter(
    alpha=EMA_CONFIG["alpha"],
    window_size=EMA_CONFIG["window_size"],
)

# Read and filter
logger.info("Starting temperature monitoring...")
try:
    for i in range(10):
        reading = sensor.read()
        if reading:
            filtered = filter.filter(reading.value)
            logger.info(
                f"Raw: {reading.value:.2f}°C, "
                f"Filtered: {filtered:.2f}°C"
            )
        
        time.sleep(DS18B20_CONFIG["sample_interval"])

except KeyboardInterrupt:
    logger.info("Monitoring stopped")
finally:
    sensor.shutdown()
    stats = filter.get_statistics()
    logger.info(f"Final statistics: {stats}")
```
```

## Testing

Run the comprehensive test suite:

```bash
# Run all tests
python -m pytest digital_twin_framework/tests/ -v

# Run specific test file
python -m pytest digital_twin_framework/tests/test_ds18b20.py -v

# Run with coverage
python -m pytest digital_twin_framework/tests/ --cov=digital_twin_framework
```

### Test Coverage
- **test_ds18b20.py**: Error handler, sensor parsing, initialization, retry logic
- **test_ema_filter.py**: Filter operations, statistics, multi-series filtering

## Requirements

```
pyyaml>=6.0         # For YAML configuration parsing
opencv-python>=4.0  # For camera access and image processing
pyzbar>=0.1.8       # For QR code detection
flask>=2.0          # For video streaming
```

**Notes:**
- Temperature sensor (DS18B20) has no external dependencies
- Arducam QR sensor requires camera access and the above libraries

## Future Enhancements

1. ✅ **DS18B20 Temperature Sensor**: Implemented with error handling
2. **MQTT Publishing**: Publish readings to MQTT broker
4. **Calibration**: Sensor calibration adjustment
5. **Data Persistence**: SQLite/InfluxDB integration
6. **Web Dashboard**: Real-time visualization
7. **Alerting**: Threshold-based alerts and notifications
8. **Threading**: Background sensor polling
9. **Alternative GPIO libs**: gpiozero, Adafruit_GPIO support
10. **Data logging**: CSV/JSON export capabilities

## Hardware Requirements

### DS18B20 Temperature Sensor
- **Sensor**: DS18B20 digital temperature sensor
- **Interface**: 1-Wire protocol via GPIO
- **Pullup Resistor**: 4.7kΩ recommended between data and VCC
- **Operating Range**: -55°C to +125°C
- **Accuracy**: ±0.5°C

## Linux Setup

### DS18B20 1-Wire Sensor
```bash
# Load 1-Wire kernel modules
sudo modprobe w1-gpio
sudo modprobe w1-therm

# Verify sensor is detected
ls /sys/bus/w1/devices/

# Test reading (should show CRC YES)
cat /sys/bus/w1/devices/28-*/w1_slave
```

## Industry Standards Compliance

This framework follows industry best practices:
- ✅ **Modular design**: Each component has single responsibility
- ✅ **Error handling**: Comprehensive retry and recovery mechanisms
- ✅ **Logging**: All operations logged for debugging and monitoring
- ✅ **Testing**: Unit tests with high coverage
- ✅ **Documentation**: Clear docstrings and examples
- ✅ **Configuration management**: External configuration files
- ✅ **Data validation**: Input/output validation
- ✅ **Thread safety**: Foundation for concurrent operations

## License

[Specify your license]

## Author

Digital Twin Development Team
