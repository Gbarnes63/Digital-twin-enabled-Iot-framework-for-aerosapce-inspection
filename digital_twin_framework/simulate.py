"""
Simulate IoT device publishing job cards, temperature, and vibration data.
Queries Azure Digital Twins via REST API for job card state and updates.
"""

import json
import os
import queue
import random
import threading
import time
from datetime import datetime

from dotenv import load_dotenv
from azure.iot.device import Message
from digital_twin_framework.publishers.azure import AzurePublisher
import requests

from digital_twin_framework.processors.filtering.ema_filter import EMAFilter
from digital_twin_framework.utils.logger import LoggerSetup
from digital_twin_framework.sensors.ds18b20.reader import DS18B20Reader
from digital_twin_framework.sensors.adxl345.reader import ADXL345Reader

# Configure logging
logger = LoggerSetup.configure("simulate")

# Load environment variables from .env at repo root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))
AZURE_CONN_STRING = os.getenv('AZURE_CONN_STRING', '').strip('"')

# Backend API URL
API_BASE_URL = 'http://localhost:5001/api'

# Queue for C2D messages
c2d_queue = queue.Queue()

# Hardcoded job cards
JOB_CARDS = [
    {
        "id": 1,
        "job_id": 1001,
        "part_id": 2001,
        "shelf_position": 1,
        "serial_number": "SN-001",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15"
    },
    {
        "id": 2,
        "job_id": 1002,
        "part_id": 2002,
        "shelf_position": 2,
        "serial_number": "SN-002",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15"
    },
    {
        "id": 3,
        "job_id": 1003,
        "part_id": 2003,
        "shelf_position": 3,
        "serial_number": "SN-003",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15"
    },
]


class SensorPublisher:
    """Background thread for publishing temperature and vibration data"""

    def __init__(self, device_client, stop_event, temp_filter, job_id):
        self.device_client = device_client
        self.stop_event = stop_event
        self.temp_filter = temp_filter
        self.job_id = job_id
        
        # Initialize sensor readers
        self.temp_reader = DS18B20Reader()
        self.vibration_reader = ADXL345Reader()
        
        self.temp_initialized = self.temp_reader.initialize()
        self.vibration_initialized = self.vibration_reader.initialize()
        
        if not self.temp_initialized:
            logger.warning("DS18B20 temperature sensor not initialized - will use fallback")
        if not self.vibration_initialized:
            logger.warning("ADXL345 vibration sensor not initialized - will use fallback")

    def run(self):
        """Publish sensor data every 10 seconds until stop_event is set"""
        while not self.stop_event.is_set():
            try:
                timestamp = datetime.utcnow().isoformat() + "Z"
                
                # Read temperature from sensor or use fallback
                if self.temp_initialized:
                    temp_reading = self.temp_reader.read()
                    if temp_reading:
                        temp_value = round(temp_reading.value, 2)
                    else:
                        temp_value = round(self.temp_filter.filter(random.uniform(20.0, 30.0)), 2)
                else:
                    temp_value = round(self.temp_filter.filter(random.uniform(20.0, 30.0)), 2)

                # Send temperature via API
                temp_payload = {
                    "type": "temperature",
                    "job_id": self.job_id,
                    "device_id": "addqual_pi",
                    "timestamp": timestamp,
                    "value": temp_value
                }
                try:
                    requests.post(f"{API_BASE_URL}/sensor-reading", json=temp_payload, timeout=5)
                    logger.info(f"Sent temperature via API: {temp_value}°C")
                except Exception as e:
                    logger.warning(f"Failed to send temperature via API: {e}")

                # Send temperature message to IoT Hub
                temp_msg = {
                    "type": "temperature",
                    "device_id": "addqual_pi",
                    "timestamp": timestamp,
                    "value": temp_value,
                }
                device_msg = Message(json.dumps(temp_msg))
                device_msg.content_type = "application/json"
                self.device_client.send_message(device_msg)

                # Read vibration from sensor or use fallback
                if self.vibration_initialized:
                    vib_reading = self.vibration_reader.read()
                    if vib_reading:
                        rms_value = round(vib_reading.get("root_mean_square", 0.0), 3)
                        vib_x = round(sum(vib_reading.get("x_values", [])) / len(vib_reading.get("x_values", [1])), 3) if vib_reading.get("x_values") else 0.0
                        vib_y = round(sum(vib_reading.get("y_values", [])) / len(vib_reading.get("y_values", [1])), 3) if vib_reading.get("y_values") else 0.0
                        vib_z = round(sum(vib_reading.get("z_values", [])) / len(vib_reading.get("z_values", [1])), 3) if vib_reading.get("z_values") else 0.0
                    else:
                        vib_x = round(random.uniform(-2.0, 2.0), 3)
                        vib_y = round(random.uniform(-2.0, 2.0), 3)
                        vib_z = round(random.uniform(8.0, 10.8), 3)
                        rms_value = round((vib_x ** 2 + vib_y ** 2 + vib_z ** 2) ** 0.5, 3)
                else:
                    vib_x = round(random.uniform(-2.0, 2.0), 3)
                    vib_y = round(random.uniform(-2.0, 2.0), 3)
                    vib_z = round(random.uniform(8.0, 10.8), 3)
                    rms_value = round((vib_x ** 2 + vib_y ** 2 + vib_z ** 2) ** 0.5, 3)

                # Send vibration via API
                vib_payload = {
                    "type": "vibration",
                    "job_id": self.job_id,
                    "device_id": "addqual_pi",
                    "timestamp": timestamp,
                    "x": vib_x,
                    "y": vib_y,
                    "z": vib_z,
                    "rms": rms_value
                }
                try:
                    requests.post(f"{API_BASE_URL}/sensor-reading", json=vib_payload, timeout=5)
                    logger.info(f"Sent vibration via API: RMS {rms_value} m/s²")
                except Exception as e:
                    logger.warning(f"Failed to send vibration via API: {e}")

                # Send vibration message to IoT Hub
                vib_msg = {
                    "type": "vibration",
                    "device_id": "addqual_pi",
                    "timestamp": timestamp,
                    "raw": {"x": vib_x, "y": vib_y, "z": vib_z},
                    "rms": rms_value
                }
                device_msg = Message(json.dumps(vib_msg))
                device_msg.content_type = "application/json"
                self.device_client.send_message(device_msg)

                # Poll every 10 seconds
                time.sleep(10)

            except Exception as e:
                logger.error(f"Error publishing sensor data: {e}")
                time.sleep(1)


def send_job_card_via_api(job_card, part_state, status="open"):
    """Send job card to API backend for ADT update"""
    timestamp = datetime.utcnow().isoformat() + "Z"
    payload = {
        "type": "job_card",
        "id": job_card["id"],
        "timestamp": timestamp,
        "job_id": job_card["job_id"],
        "part_id": job_card["part_id"],
        "shelf_position": job_card["shelf_position"],
        "serial_number": job_card["serial_number"],
        "customer_name": job_card["customer_name"],
        "part_state": part_state,
        "status": status,
        "created_by": job_card["created_by"],
        "date_created": job_card["date_created"]
    }
    try:
        response = requests.post(f"{API_BASE_URL}/job-card", json=payload, timeout=5)
        if response.status_code == 200:
            logger.info(f"Job card sent to API: part_state={part_state}")
        else:
            logger.warning(f"API returned status {response.status_code}: {response.text}")
    except Exception as e:
        logger.error(f"Failed to send job card via API: {e}")


def query_job_card_state(job_id):
    """Query ADT for current job card state via API"""
    try:
        response = requests.get(f"{API_BASE_URL}/job-card/{job_id}", timeout=5)
        if response.status_code == 200:
            job_card_data = response.json()
            
            # Print job card details to console
            logger.info(
                f"Job card {job_id}: part_state={job_card_data.get('part_state')}, "
                f"status={job_card_data.get('status')}"
            )
            
            return job_card_data
        else:
            logger.warning(f"Failed to query job card {job_id}: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"Failed to query job card via API: {e}")
        return None


def query_sensor_data(job_id):
    """Query sensor data from ADT via API"""
    try:
        response = requests.get(f"{API_BASE_URL}/sensor-data/{job_id}", timeout=5)
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"Failed to query sensor data for {job_id}: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"Failed to query sensor data via API: {e}")
        return None





def scan_qr_code():
    """
    Simulate continuous QR code scanning.
    Returns a QR code payload when successfully detected.
    In real environment, this would use the camera to scan QR codes.
    """
    # Randomly select a job card to simulate QR detection
    if random.random() < 0.3:  # 30% chance to detect a QR code every call
        job_card = random.choice(JOB_CARDS)
        qr_payload = {
            "job_id": job_card["job_id"],
            "part_id": job_card["part_id"],
            "serial_number": job_card["serial_number"],
            "customer_name": job_card["customer_name"],
            "shelf_position": job_card["shelf_position"],
        }
        logger.info(f"QR Code detected: Job ID {job_card['job_id']}")
        return qr_payload
    return None


def validate_qr_code(qr_data):
    """
    Send QR data to Azure Function App for validation.
    The Function App will validate and respond with success or failure.
    """
    try:
        payload = {
            "qr_data": qr_data,
            "device_id": "addqual_pi",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        response = requests.post(f"{API_BASE_URL}/validate-qr", json=payload, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == "success":
                logger.info(f"QR validation successful for job {qr_data['job_id']}")
                return True
            else:
                logger.info(f"QR validation failed for job {qr_data['job_id']}: {result.get('message')}")
                return False
        else:
            logger.warning(f"QR validation returned status {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"Failed to validate QR code: {e}")
        return False


def set_current_job_in_backend(job_data):
    """Notify backend that this is the current active job"""
    try:
        # Update server's current_job via API call
        # For now, we'll send a POST to set it (you may need to add this endpoint)
        logger.info(f"Setting current job in backend: Job {job_data['job_id']}")
        # Backend will have this set internally when job card is created
        return True
    except Exception as e:
        logger.error(f"Failed to set current job: {e}")
        return False


def process_active_job(job_card):
    """
    Process an active job: send job card, start sensor publishing.
    Called after successful QR validation.
    """
    logger.info(f"Processing job card {job_card['id']} (job_id={job_card['job_id']})")

    # Send job card to ADT with initial state
    logger.info("Sending job card to ADT with 'pending' state")
    send_job_card_via_api(job_card, "pending")
    
    # Set as current job in backend
    try:
        requests.post(f"{API_BASE_URL}/current-job", json=job_card, timeout=5)
        logger.info(f"Set job {job_card['job_id']} as current job")
    except Exception as e:
        logger.debug(f"Could not set current job: {e}")
    
    time.sleep(1)
    
    # Query ADT to verify job card was created and print details
    logger.info("Querying ADT for job card details...")
    retrieved_job_card = query_job_card_state(job_card["job_id"])
    
    if retrieved_job_card:
        logger.info("Job card confirmed in ADT")
        # Print verification status
        logger.info(f">>> VERIFICATION STATUS: {retrieved_job_card.get('part_state', 'unknown').upper()}")
    else:
        logger.warning("Failed to retrieve job card from ADT")
        return
    
    time.sleep(1)
    
    # Update to "scanning" state (sensor data collection about to start)
    logger.info("Updating job card state to 'scanning'...")
    send_job_card_via_api(job_card, "scanning")
    time.sleep(1)
    
    # Query ADT to verify state change
    logger.info("Querying ADT for updated job card state...")
    retrieved_job_card = query_job_card_state(job_card["job_id"])
    if retrieved_job_card:
        logger.info(f">>> VERIFICATION STATUS: {retrieved_job_card.get('part_state', 'unknown').upper()}")
    
    # Initialize AzurePublisher and reuse its client
    azure_publisher = None
    device_client = None
    try:
        if not AZURE_CONN_STRING:
            raise Exception("AZURE_CONN_STRING not set")
        azure_publisher = AzurePublisher(connection_string=AZURE_CONN_STRING)
        device_client = getattr(azure_publisher, 'client', None)
        if azure_publisher and not getattr(azure_publisher, 'is_connected', False):
            try:
                azure_publisher._connect()
            except Exception:
                pass
    except Exception as e:
        logger.error(f"Failed to get IoT Hub client from AzurePublisher: {e}")
        device_client = None
    
    if device_client:
        # Start sensor publishing thread - runs for 60 seconds
        logger.info("Starting sensor data collection (60 seconds)...")
        stop_sensor_event = threading.Event()
        temp_filter = EMAFilter(alpha=0.3)
        sensor_publisher = SensorPublisher(device_client, stop_sensor_event, temp_filter, job_card["job_id"])
        sensor_thread = threading.Thread(target=sensor_publisher.run, daemon=False)
        sensor_thread.start()

        # Let sensor thread run for 60 seconds
        time.sleep(60)

        # Stop sensor thread
        stop_sensor_event.set()
        sensor_thread.join(timeout=5)
        logger.info("Sensor data collection stopped")

        # Update to "complete" state
        logger.info("Updating job card state to 'complete'...")
        send_job_card_via_api(job_card, "complete", status="closed")
        time.sleep(1)
        
        # Query ADT final state
        logger.info("Querying ADT for final job card state...")
        retrieved_job_card = query_job_card_state(job_card["job_id"])
        if retrieved_job_card:
            logger.info(f">>> VERIFICATION STATUS: {retrieved_job_card.get('part_state', 'unknown').upper()}")
            logger.info("Job card processing complete")
        else:
            logger.warning("Failed to retrieve final job card state")

        # Do not disconnect the publisher — it is a shared singleton used by server.py
    else:
        logger.error("Cannot process job - IoT Hub connection failed")
        send_job_card_via_api(job_card, "failed")
        retrieved_job_card = query_job_card_state(job_card["job_id"])
        if retrieved_job_card:
            logger.info(f">>> VERIFICATION STATUS: {retrieved_job_card.get('part_state', 'unknown').upper()}")


def main():
    """
    Main simulation loop.
    Continuously scans for QR codes, validates them, and processes active jobs.
    """
    logger.info("Starting continuous QR code scanning simulation...")
    logger.info("Scanning for QR codes every 2 seconds...")
    logger.info("Will attempt validation when QR is detected...")
    
    # Track recently validated job IDs to avoid immediate re-scanning
    recently_validated = set()
    validation_retry_count = {}
    
    try:
        while True:
            try:
                # STEP 1: Continuously scan for QR codes
                qr_data = scan_qr_code()
                
                if qr_data:
                    job_id = qr_data["job_id"]
                    
                    # Check if we've already processed this job recently
                    if job_id in recently_validated:
                        logger.info(f"Job {job_id} already processed recently, skipping...")
                        time.sleep(2)
                        continue
                    
                    # STEP 2: Validate QR code with Azure Function App
                    logger.info(f"Attempting to validate QR code for Job {job_id}...")
                    if validate_qr_code(qr_data):
                        # Validation successful
                        recently_validated.add(job_id)
                        
                        # Find the corresponding job card
                        job_card = next((jc for jc in JOB_CARDS if jc["job_id"] == job_id), None)
                        if job_card:
                            # STEP 3: Process the active job
                            process_active_job(job_card)
                            
                            # Clear from recently validated after processing
                            recently_validated.discard(job_id)
                            validation_retry_count.pop(job_id, None)
                        else:
                            logger.warning(f"Job card not found for Job ID {job_id}")
                    else:
                        # Validation failed, retry
                        retry_count = validation_retry_count.get(job_id, 0)
                        if retry_count < 3:  # Max 3 retries
                            validation_retry_count[job_id] = retry_count + 1
                            logger.info(f"Retrying validation for Job {job_id} (attempt {retry_count + 2}/4)...")
                            time.sleep(5)  # Wait before retry
                        else:
                            logger.warning(f"Max validation retries exceeded for Job {job_id}")
                            validation_retry_count.pop(job_id, None)
                            time.sleep(2)
                else:
                    # No QR detected, wait before next scan attempt
                    logger.debug("No QR code detected, scanning...")
                    time.sleep(2)
                    
            except Exception as e:
                logger.error(f"Error in main scanning loop: {e}")
                time.sleep(2)
                
    except KeyboardInterrupt:
        logger.info("Simulation stopped by user")
    except Exception as e:
        logger.error(f"Fatal error in simulation: {e}")
    finally:
        logger.info("Simulation ended")


if __name__ == "__main__":
    main()
