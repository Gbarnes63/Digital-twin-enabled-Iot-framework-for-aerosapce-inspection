# Sampling Module

This module provides sensor data sampling utilities for the Digital Twin Framework.

## Overview

The sampling module contains two main samplers:

### 1. Temperature Sampler (`temperature_sampler.py`)
Samples temperature every 5 seconds for 30 minutes.

**Features:**
- Reads from DS18B20 temperature sensor
- Samples at 5-second intervals
- Runs for 30 minutes by default (configurable)
- Saves data to CSV file with timestamps
- Logs all sampling activity

**Usage:**
```bash
python -m digital_twin_framework.sampling.temperature_sampler
```

**Output:**
CSV file saved to `sampling/data/temperature_samples_YYYYMMDD_HHMMSS.csv` with columns:
- Timestamp (ISO format)
- Temperature (°C)
- Sensor ID
- Sample Number

### 2. Vibration Sampler (`vibration_sampler.py`)
Samples vibration continuously every 5 seconds until user stops (Ctrl+C).

**Features:**
- Reads from ADXL345 accelerometer sensor
- Samples at 5-second intervals
- Runs indefinitely until interrupted
- Saves data to CSV file with timestamps
- Records raw acceleration and vibration magnitude
- Logs all sampling activity

**Usage:**
```bash
python -m digital_twin_framework.sampling.vibration_sampler
```

**Stop sampling:** Press `Ctrl+C` to stop data collection.

**Output:**
CSV file saved to `sampling/data/vibration_samples_YYYYMMDD_HHMMSS.csv` with columns:
- Timestamp (ISO format)
- Magnitude (m/s²)
- X Vibration (m/s²)
- Y Vibration (m/s²)
- Z Vibration (m/s²)
- Raw X (m/s²)
- Raw Y (m/s²)
- Raw Z (m/s²)
- Sensor ID
- Sample Number

## Data Storage

All sampled data is stored in the `sampling/data/` directory with filenames that include:
- Sensor type (temperature or vibration)
- Date and time of sampling (YYYYMMDD_HHMMSS format)

## Customization

### Temperature Sampler
You can customize the sampling duration and interval:

```python
from digital_twin_framework.sampling.temperature_sampler import sample_temperature

# Sample for 60 minutes with 10-second intervals
sample_temperature(duration_minutes=60, interval_seconds=10)
```

### Vibration Sampler
You can customize the sampling interval:

```python
from digital_twin_framework.sampling.vibration_sampler import sample_vibration

# Sample with 2-second intervals
sample_vibration(interval_seconds=2)
```

## Error Handling

Both samplers include:
- Exception handling for sensor read failures
- Logging of all errors and warnings
- Graceful shutdown on Ctrl+C
- Automatic retry on transient failures
