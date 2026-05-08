"""Temperature sensor sampler: periodic readings saved to CSV."""

import csv
import time
import logging
from datetime import datetime
from pathlib import Path

from digital_twin_framework.sensors.ds18b20.reader import DS18B20Reader


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def sample_temperature(duration_minutes: int = 30, interval_seconds: int = 5):
    # Initialize sensor
    reader = DS18B20Reader()
    
    if not reader.initialize():
        logger.error("Failed to initialize DS18B20 sensor")
        return
    
    # Create output directory if it doesn't exist
    output_dir = Path(__file__).parent / "data"
    output_dir.mkdir(exist_ok=True)
    
    # Create CSV file with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_file = output_dir / f"temperature_samples_{timestamp}.csv"
    
    logger.info(f"Starting temperature sampling for {duration_minutes} minutes")
    logger.info(f"Sampling interval: {interval_seconds} seconds")
    logger.info(f"Output file: {csv_file}")
    
    # Calculate total samples
    total_samples = (duration_minutes * 60) // interval_seconds
    
    # Open CSV file and write header
    with open(csv_file, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Timestamp', 'Temperature (°C)', 'Sensor ID', 'Sample Number'])
        
        start_time = time.time()
        sample_count = 0
        
        try:
            while sample_count < total_samples:
                try:
                    # Read temperature
                    reading = reader.read()
                    
                    if reading is not None:
                        sample_count += 1
                        timestamp_str = reading.timestamp.isoformat()
                        temp_value = reading.value
                        sensor_id = reading.sensor_id
                        
                        # Write to CSV
                        writer.writerow([
                            timestamp_str,
                            f"{temp_value:.2f}",
                            sensor_id,
                            sample_count
                        ])
                        file.flush()
                        
                        logger.info(
                            f"Sample {sample_count}/{total_samples}: "
                            f"Temperature = {temp_value:.2f}°C"
                        )
                    else:
                        logger.warning("Failed to read temperature sensor")
                    
                    # Sleep for the interval
                    time.sleep(interval_seconds)
                    
                except Exception as e:
                    logger.error(f"Error reading temperature: {e}")
                    time.sleep(interval_seconds)
        
        except KeyboardInterrupt:
            logger.info("Temperature sampling stopped by user")
        
        finally:
            elapsed_time = time.time() - start_time
            logger.info(f"Sampling completed. Total samples: {sample_count}")
            logger.info(f"Total time: {elapsed_time:.2f} seconds")
            logger.info(f"Results saved to: {csv_file}")


if __name__ == "__main__":
    sample_temperature()
