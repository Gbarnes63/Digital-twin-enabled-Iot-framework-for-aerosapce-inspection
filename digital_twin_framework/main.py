
import logging
import json
import time
import os
from typing import Optional
from dotenv  import load_dotenv

from digital_twin_framework.utils import LoggerSetup
from digital_twin_framework.sensors.ds18b20 import DS18B20Reader
from digital_twin_framework.sensors.arducam import ArducamQRReader
from digital_twin_framework.processors.filtering import EMAFilter
from digital_twin_framework.config.settings import DS18B20_CONFIG, EMA_CONFIG, ARDUCAM_CONFIG
from digital_twin_framework.publishers.azure import AzurePublisher
from digital_twin_framework.sensors.adxl345.reader import ADXL345Reader






# Configure logging
logger = LoggerSetup.configure("example_temperature_sensor")
load_dotenv()  # Load environment variables from .env file
azure_conn_string = os.getenv("AZURE_CONN_STRING")



class TemperatureSensorPipeline:
    """Pipeline for temperature sensor reading and filtering."""

    def __init__(
        self,
        sensor_path: Optional[str] = None,
        sensor_id: Optional[str] = None,
    ):
        
        self.sensor = DS18B20Reader(
            sensor_path=sensor_path,
            sensor_id=sensor_id,
            max_retries=DS18B20_CONFIG["max_retries"],
            retry_delay=DS18B20_CONFIG["retry_delay"],
        )
        
        # Initialize EMA filter
        self.filter = EMAFilter(
            alpha=EMA_CONFIG["alpha"],
            window_size=EMA_CONFIG["window_size"],
        )
        
        # Initialize Arducam QR reader
        self.qr_reader = ArducamQRReader()
        self.vib_reader = ADXL345Reader()
        
        self.initialized = False

    
    def initialize(self) -> bool:
        if not self.sensor.initialize():
            logger.error("Failed to initialize DS18B20 sensor")
            return False
        
        if not self.qr_reader.initialize():
            logger.error("Failed to initialize Arducam QR reader")
            return False
        if not self.vib_reader.initialize():
            logger.error("Failed to initialize ADXL345 accelerometer reader")
            return False
        
        self.qr_reader.start_streaming()
        logger.info("Flask streaming started on http://0.0.0.0:5000")
        
        self.initialized = True
        logger.info("Temperature sensor pipeline initialized")
        
        return True
    
    def read_temperature(self) -> Optional[dict]:
        """Read temperature with EMA filtering."""
        if not self.initialized:
            logger.error("Pipeline not initialized")
            return None
        
        # Read raw temperature
        reading = self.sensor.read()
        
        
        if reading is None:
            logger.warning("Failed to read temperature")
            return None
        
        raw_temp = reading.value
        
        # Apply EMA filter
        filtered_temp = self.filter.filter(raw_temp)
        
        # Get statistics
        stats = self.filter.get_statistics()
        
        result = {
            "id":reading.metadata['device_path'],
            "type":'temp',
            "timestamp": reading.timestamp.isoformat(),
            "raw_temperature": raw_temp,
            "filtered_temperature": filtered_temp,
            "unit": reading.unit,
            "filter_stats": stats,
        }
        
        logger.info(
            f"Temperature - Raw: {raw_temp}°C, Filtered: {filtered_temp:.2f}°C"
        )
        
        # no MQTT publishing
        
        return result
    
    def read_qr_code(self) -> Optional[dict]:
        """Return latest QR scan dict, or None if no new scan."""
        if not self.initialized:
            return None
        
        scan = self.qr_reader.read()
        if scan:
            logger.info(f"QR Code scanned: {scan['qr_code_value']}")
            # print(scan)
            return scan
        return None

    def read_accelerometer(self) -> Optional[dict]:
        """
        Read ADXL345 data in batches from motion sensor.
        """
        if not self.initialized:
            return None

        reading = self.vib_reader.read()
        if reading is None:
            logger.warning("Failed to read ADXL345 accelerometer")
            return None

        logger.info(f"ADXL345 RMS: {reading['root_mean_square']:.4f}")
        # print(json.dumps(reading, indent=4))
        az_publisher.publish(reading)
        return reading

    def get_sensor_status(self) -> dict:
        """Get sensor status and error information."""
        status = {
            "initialized": self.initialized,
            "sensor_status": self.sensor.get_status(),
            "error_summary": self.sensor.get_error_summary(),
            "filter_stats": self.filter.get_statistics(),
            "adxl_status": self.vib_reader.get_status(),
        }
        return status
    
    def shutdown(self) -> None:
        """Shutdown the sensor and close MQTT connection."""
        self.sensor.shutdown()
        # nothing to close
        self.initialized = False
        logger.info("Temperature sensor pipeline shutdown")


def main():
    """Main example function."""
    # Initialize
    if not pipeline.initialize():
        logger.error("Failed to initialize pipeline")
        return

    try:
        logger.info("Entering continuous read loop (CTRL+C to exit)")
        while True:
            result = pipeline.read_temperature()
            if result:
                pass

            qr_result = pipeline.read_qr_code()
            if qr_result:
                pass

            accel_result = pipeline.read_accelerometer()
            if accel_result:
                # already printed in read_accelerometer
                pass

            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Stopping continuous read loop")
    except Exception as e:
        logger.error(f"Error during operation: {str(e)}", exc_info=True)
    finally:
        pipeline.shutdown()
        logger.info("Final sensor status:")
        status = pipeline.get_sensor_status()
        logger.info(f"Error summary: {status['error_summary']}")
        logger.info(f"Filter stats: {status['filter_stats']}")
    
az_publisher = AzurePublisher(connection_string=azure_conn_string)
pipeline = TemperatureSensorPipeline(
    sensor_path=DS18B20_CONFIG["sensor_path"],
    sensor_id=DS18B20_CONFIG["sensor_id"],
    # MQTT parameters removed
)
if __name__ == "__main__":
    main()