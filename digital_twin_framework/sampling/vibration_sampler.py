"""
Vibration Sensor Sampler
Samples summary RMS and raw x,y,z data.
Prints summary and raw sample previews to console.
"""

import csv
import time
import logging
from datetime import datetime
from pathlib import Path

from digital_twin_framework.sensors.adxl345.reader import ADXL345Reader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def sample_vibration(interval_seconds: int = 0.5):
    reader = ADXL345Reader()
    
    if not reader.initialize():
        logger.error("Failed to initialize ADXL345 sensor")
        return
    
    output_dir = Path(__file__).parent / "data"
    output_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary_csv = output_dir / f"vibration_summary_{timestamp}.csv"
    raw_csv = output_dir / f"vibration_raw_{timestamp}.csv"
    
    print(f"Starting vibration sampling")
    print(f"Summary: {summary_csv.name}")
    print(f"Raw: {raw_csv.name}")
    
    try:
        with open(summary_csv, mode='w', newline='') as f_sum, \
             open(raw_csv, mode='w', newline='') as f_raw:
            
            sum_writer = csv.writer(f_sum)
            raw_writer = csv.writer(f_raw)
            
            # Headers
            sum_writer.writerow(['Timestamp', 'RMS Magnitude (m/s²)', 'Sensor ID', 'Bundle_ID'])
            raw_writer.writerow(['Timestamp', 'Raw_X', 'Raw_Y', 'Raw_Z', 'Bundle_ID'])
            
            start_time = time.time()
            bundle_count = 0
            
            while True:
                try:
                    reading = reader.read()
                    
                    if reading:
                        bundle_count += 1
                        ts = reading.get('timestamp')
                        rms = reading.get('root_mean_square', 0)
                        s_id = reading.get('sensor_id', 'adxl345')
                        
                        sum_writer.writerow([ts, f"{rms:.4f}", s_id, bundle_count])
                        f_sum.flush()

                        x_vals = reading.get('x_values', [])
                        y_vals = reading.get('y_values', [])
                        z_vals = reading.get('z_values', [])
                        
                        print(f" [BUNDLE #{bundle_count}] @ {ts}")
                        print(f"  > RMS Magnitude: {rms:.4f} m/s²")
                        print(f"  > Raw Data (first 3 of {len(x_vals)} points):")
                        
                        for i, (x, y, z) in enumerate(zip(x_vals, y_vals, z_vals)):
                            # Write all points to CSV
                            raw_writer.writerow([ts, f"{x:.4f}", f"{y:.4f}", f"{z:.4f}", bundle_count])
                            
                            # Print only the first 3 to console to keep it readable
                            if i < 3:
                                print(f"    Point {i+1}: X={x:>7.4f} | Y={y:>7.4f} | Z={z:>7.4f}")
                        
                        f_raw.flush()
                        print(f"  > Status: Saved to {raw_csv.name}\n")
                        
                    else:
                        logger.warning("No data received from sensor bundle.")
                    
                    time.sleep(interval_seconds)
                    
                except Exception as e:
                    logger.error(f"Sampling error: {e}")
                    time.sleep(interval_seconds)
                    
    except KeyboardInterrupt:
        print("Vibration sampling stopped by user.")
    finally:
        elapsed = time.time() - start_time
        print(f"Final count: {bundle_count} bundles over {elapsed:.1f}s")

if __name__ == "__main__":
    sample_vibration()
