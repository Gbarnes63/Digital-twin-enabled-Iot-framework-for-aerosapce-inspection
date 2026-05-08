"""IoT simulation: QR scan, Azure validation, and sensor publishing."""

import json
import os
import time
import threading
from datetime import datetime
from typing import Dict, Any
from dotenv import load_dotenv

from digital_twin_framework.sensors.arducam.reader import ArducamQRReader
from digital_twin_framework.sensors.ds18b20.reader import DS18B20Reader
from digital_twin_framework.sensors.adxl345.reader import ADXL345Reader
from digital_twin_framework.utils.logger import LoggerSetup
from digital_twin_framework.utils.jobcard_db import (
    init_db,
    upsert_job_card,
    update_job_card_status,
)
import requests

logger = LoggerSetup.configure("simulate")

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))
API_BASE_URL = 'http://10.60.225.127:5001/api'

JOB_CARDS_JSON_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'job_cards.json'))

_DEFAULT_JOB_CARDS = [
    {
        "id": 1,
        "job_id": 1001,
        "part_id": 1,
        "shelf_position": 1,
        "serial_number": "SN-001",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15",
        "status": "open",
        "part_state": "pending",
    },
    {
        "id": 2,
        "job_id": 1002,
        "part_id": 2,
        "shelf_position": 2,
        "serial_number": "SN-002",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15",
        "status": "open",
        "part_state": "pending",
    },
    {
        "id": 3,
        "job_id": 1003,
        "part_id": 3,
        "shelf_position": 3,
        "serial_number": "SN-003",
        "customer_name": "AddQual Test",
        "created_by": "simulate.py",
        "date_created": "2025-01-15",
        "status": "open",
        "part_state": "pending",
    },
]


def _load_job_cards_from_file():
    """Read job cards from job_cards.json, seeding defaults if the file is absent."""
    if not os.path.exists(JOB_CARDS_JSON_PATH):
        try:
            with open(JOB_CARDS_JSON_PATH, 'w') as f:
                json.dump(_DEFAULT_JOB_CARDS, f, indent=2)
            logger.info(f"Created {JOB_CARDS_JSON_PATH} with default job cards")
        except Exception as e:
            logger.warning(f"Could not create job_cards.json: {e}")
        return list(_DEFAULT_JOB_CARDS)
    try:
        with open(JOB_CARDS_JSON_PATH, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Could not read job_cards.json, using defaults: {e}")
        return list(_DEFAULT_JOB_CARDS)


def _dashboard_sync_loop():
    """Daemon loop: poll job_cards.json every 3s and push changes to the backend."""
    last_sig = None
    while True:
        try:
            cards = _load_job_cards_from_file()
            sig = json.dumps(cards, sort_keys=True)
            if sig != last_sig:
                last_sig = sig
                for card in cards:
                    try:
                        requests.post(f"{API_BASE_URL}/job-card", json=card, timeout=3)
                    except Exception:
                        pass
                logger.info("Dashboard sync: pushed job card updates to backend")
        except Exception as e:
            logger.debug(f"Dashboard sync error: {e}")
        time.sleep(3)


current_job_id = None
verification_status = "no_job"


class QRValidationWorker:
    """Worker thread for QR code reading and validation."""

    def __init__(self, job_card: Dict[str, Any]):
        self.job_card = job_card
        self.qr_reader = ArducamQRReader()
        self.stop_event = threading.Event()
        self.qr_reader.initialize()
        self.validated = False

    def run(self):
        """Scan QR codes and send for validation."""
        global verification_status, azure_publisher

        logger.info(f"Starting QR validation for job {self.job_card['job_id']}")
        verification_status = "scanning"

        notify_verification_status("scanning")

        max_attempts = 100
        attempt = 0

        while not self.stop_event.is_set() and attempt < max_attempts:
            try:
                qr_data = self.qr_reader.read_raw()

                if qr_data and qr_data != self.job_card['part_id']:
                    logger.info(f"Scanned QR: {qr_data}")

                    validation_payload = {
                        "type": "qr_validate",
                        "id": "Arducam-b0250-imx477-hq",
                        "qr_code_value": str(qr_data),
                        "timestamp": datetime.now().isoformat()
                    }
                    try:
                        requests.post(f"{API_BASE_URL}/iot/publish", json=validation_payload, timeout=5)
                        logger.info(f"Sent QR validation via server proxy: {qr_data}")
                    except Exception as e:
                        logger.warning(f"Failed to send QR validation: {e}")

                    if self._wait_for_validation_response(30):
                        self.validated = True
                        break

                time.sleep(0.5)
                attempt += 1

            except Exception as e:
                logger.error(f"Error in QR validation: {e}")
                time.sleep(1)

        if not self.validated:
            logger.warning("QR validation timeout or failed")
            verification_status = "failed"
            notify_verification_status("failed")

        self.stop_event.set()

    def _wait_for_validation_response(self, timeout: int) -> bool:
        """Poll server for QR validation result."""
        job_id = str(self.job_card.get('job_id', ''))
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                resp = requests.get(
                    f"{API_BASE_URL}/qr-validation-result",
                    params={"job_id": job_id},
                    timeout=3
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    if payload.get('status') == 'pending':
                        time.sleep(0.5)
                        continue

                    logger.info(f"Received validation result: {payload}")
                    ts = payload.get('timestamp') or datetime.utcnow().isoformat() + "Z"
                    try:
                        job_id_int = int(job_id)
                    except ValueError:
                        job_id_int = None

                    if payload.get('status', '').lower() == 'success':
                        if job_id_int:
                            update_job_card_status(job_id_int, part_state='validated', status='open', timestamp=ts)
                        notify_verification_status('validated')
                        logger.info("QR validation success")
                        return True
                    else:
                        if job_id_int:
                            update_job_card_status(job_id_int, part_state='failed', status='failed', timestamp=ts)
                        notify_verification_status('failed')
                        logger.warning("QR validation failed")
                        return False
            except Exception as e:
                logger.debug(f"Polling validation result: {e}")
                time.sleep(0.5)

        return False

    def stop(self):
        """Stop the QR reader."""
        self.stop_event.set()


class SensorPublisher:
    """Worker thread for publishing sensor data every 10 seconds."""

    def __init__(self, job_id: int):
        self.job_id = job_id
        self.stop_event = threading.Event()

        self.temp_reader = DS18B20Reader()
        self.vibration_reader = ADXL345Reader()

        self.temp_initialized = self.temp_reader.initialize()
        self.vibration_initialized = self.vibration_reader.initialize()

        self.temp_readings = []
        self.vib_readings = []

        if not self.temp_initialized:
            logger.warning("DS18B20 temperature sensor not initialized")
        if not self.vibration_initialized:
            logger.warning("ADXL345 vibration sensor not initialized")

    def run(self):
        """Publish sensor data every 10 seconds."""
        global verification_status

        logger.info(f"Starting sensor publisher for job {self.job_id}")
        print(f"Sensor publisher started - Job {self.job_id}")
        print(f"Temp: {self.temp_initialized}, Vibration: {self.vibration_initialized}")

        verification_status = "validated"
        notify_verification_status("validated")

        reading_count = 0
        while not self.stop_event.is_set():
            try:
                reading_count += 1
                timestamp = datetime.utcnow().isoformat() + "Z"

                print(f"Reading cycle {reading_count} - {timestamp}")

                if self.temp_initialized:
                    temp_reading = self.temp_reader.read()
                    if temp_reading:
                        temp_value = temp_reading.value
                        self.temp_readings.append(temp_value)
                        self._print_temp_stats()
                        self._publish_temperature(temp_value, timestamp)
                else:
                    temp_value = 22.0 + (hash(str(time.time())) % 10)
                    self.temp_readings.append(temp_value)
                    print(f"[FALLBACK] Temperature mock data: {temp_value}°C")
                    self._print_temp_stats()
                    self._publish_temperature(temp_value, timestamp)

                if self.vibration_initialized:
                    vib_reading = self.vibration_reader.read()
                    if vib_reading:
                        self.vib_readings.append(vib_reading)
                        self._print_vib_stats()
                        self._publish_vibration(vib_reading, timestamp)
                else:
                    vib_reading = {
                        "rms": 0.5 + (hash(str(time.time())) % 5) / 10,
                        "raw": {"x": 0.1, "y": 0.1, "z": 0.1}
                    }
                    self.vib_readings.append(vib_reading)
                    rms = vib_reading.get('rms', 0)
                    print(f"[FALLBACK] Vibration mock data: RMS={rms:.3f}")
                    self._print_vib_stats()
                    self._publish_vibration(vib_reading, timestamp)

                time.sleep(10)

            except Exception as e:
                logger.error(f"Error in sensor publisher: {e}")
                print(f"Sensor publisher error: {e}")
                time.sleep(10)

    def _print_temp_stats(self):
        """Print temperature statistics."""
        if not self.temp_readings:
            return
        temps = self.temp_readings
        print(
            f"Temperature: {len(temps)} readings, current={temps[-1]:.2f}°C, "
            f"min={min(temps):.2f}°C, max={max(temps):.2f}°C, avg={sum(temps)/len(temps):.2f}°C"
        )

    def _print_vib_stats(self):
        """Print vibration statistics."""
        if not self.vib_readings:
            return
        vibs = self.vib_readings
        rms_values = [v.get('rms', 0) for v in vibs]

        x_values = [v.get('raw', {}).get('x', 0) for v in vibs]
        y_values = [v.get('raw', {}).get('y', 0) for v in vibs]
        z_values = [v.get('raw', {}).get('z', 0) for v in vibs]

        print(
            f"Vibration: {len(vibs)} readings, RMS current={rms_values[-1]:.4f}, "
            f"min={min(rms_values):.4f}, max={max(rms_values):.4f}"
        )
        print(f"Last X={x_values[-1]:.4f}, Y={y_values[-1]:.4f}, Z={z_values[-1]:.4f}")

    def _publish_temperature(self, value: float, timestamp: str):
        """Publish temperature reading."""
        try:
            payload = {
                "type": "temperature",
                "job_id": self.job_id,
                "value": value,
                "unit": "celsius",
                "timestamp": timestamp
            }

            logger.info(f"Publishing temperature: {value}°C for job {self.job_id}")
            print(f"Sending temperature: {value:.2f}°C")

            response = requests.post(f"{API_BASE_URL}/sensor-reading", json=payload)
            if response.status_code == 200:
                logger.info(f"Temperature posted: {value}°C")
            else:
                logger.warning(f"Temperature post failed: {response.status_code}")
                print(f"Temperature POST failed (HTTP {response.status_code})")
        except Exception as e:
            logger.error(f"Error publishing temperature: {e}")
            print(f"Temperature error: {e}")

    def _publish_vibration(self, vib_data: Dict, timestamp: str):
        """Publish vibration reading."""
        try:
            raw_data = vib_data.get('raw', {})
            rms = vib_data.get('rms', 0)
            payload = {
                "type": "vibration",
                "job_id": self.job_id,
                "x": raw_data.get('x', 0),
                "y": raw_data.get('y', 0),
                "z": raw_data.get('z', 0),
                "rms": rms,
                "timestamp": timestamp
            }

            logger.info(f"Publishing vibration RMS: {rms} for job {self.job_id}")
            print(
                f"Sending vibration: RMS={rms:.4f} "
                f"X={raw_data.get('x', 0):.4f} Y={raw_data.get('y', 0):.4f} Z={raw_data.get('z', 0):.4f}"
            )

            response = requests.post(f"{API_BASE_URL}/sensor-reading", json=payload)
            if response.status_code == 200:
                logger.info(f"Vibration posted: RMS {rms}")
            else:
                logger.warning(f"Vibration post failed: {response.status_code}")
                print(f"Vibration POST failed (HTTP {response.status_code})")
        except Exception as e:
            logger.error(f"Error publishing vibration: {e}")
            print(f"Vibration error: {e}")

    def stop(self):
        """Stop the sensor publisher."""
        self.stop_event.set()


def notify_verification_status(status: str):
    """Send verification status to frontend via WebSocket."""
    try:
        payload = {
            "type": "verification_status",
            "status": status,
            "timestamp": datetime.now().isoformat()
        }

        response = requests.post(f"{API_BASE_URL}/verification-status", json=payload, timeout=2)
        if response.status_code == 200:
            logger.info(f"Notified frontend of status: {status}")
        else:
            logger.warning(f"Failed to notify frontend: {response.status_code}")
    except Exception as e:
        logger.debug(f"Could not notify frontend: {e}")


def post_job_card_to_backend(job_card: Dict[str, Any]):
    """Post job card to backend."""
    try:
        payload = {
            **job_card,
            "status": "open",
            "part_state": "pending",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }

        try:
            upsert_job_card(payload)
            logger.info(f"Saved job card {job_card['job_id']} to local DB")
        except Exception as e:
            logger.warning(f"Failed to write job card to local DB: {e}")

        try:
            response = requests.post(f"{API_BASE_URL}/job-card", json=payload, timeout=5)
            if response.status_code == 200:
                logger.info(f"Posted job card {job_card['job_id']} to backend")
            else:
                logger.warning(f"Failed to post job card: {response.status_code}")
        except Exception as e:
            logger.debug(f"Could not POST job card to backend: {e}")

        try:
            requests.post(f"{API_BASE_URL}/current-job", json=payload, timeout=5)
            logger.info(f"Set job {job_card['job_id']} as current job in backend")
        except Exception as e:
            logger.debug(f"Could not set current job: {e}")

        try:
            if azure_publisher:
                azure_publisher.publish({"type": "job_card", **payload})
                logger.info(f"Published job card {job_card['job_id']} to Azure IoT Hub")
        except Exception as e:
            logger.warning(f"Failed to publish job card to Azure: {e}")

    except Exception as e:
        logger.error(f"Error posting job card: {e}")


def main():
    """Main simulation workflow."""
    global current_job_id, verification_status

    logger.info("Starting IoT device simulation")

    try:
        init_db()
        logger.info("Initialized local job_cards.db")
    except Exception as e:
        logger.warning(f"Could not initialize job_cards.db: {e}")

    try:
        job_cards = _load_job_cards_from_file()
        logger.info(f"Loaded {len(job_cards)} job cards from {JOB_CARDS_JSON_PATH}")

        for job_card in job_cards:
            post_job_card_to_backend(job_card)

        sync_thread = threading.Thread(target=_dashboard_sync_loop, daemon=True, name="dashboard-sync")
        sync_thread.start()
        logger.info("Dashboard sync thread started")

        verification_status = "pending"
        notify_verification_status("pending")

        current_job = job_cards[0]
        current_job_id = current_job['job_id']

        logger.info(f"Starting workflow for job {current_job_id}")

        qr_worker = QRValidationWorker(current_job)
        qr_thread = threading.Thread(target=qr_worker.run, daemon=False)
        qr_thread.start()
        logger.info("QR validation started")

        sensor_publisher = SensorPublisher(current_job_id)
        sensor_thread = threading.Thread(target=sensor_publisher.run, daemon=False)
        sensor_thread.start()
        logger.info("Sensor publisher started")

        verification_status = "complete"
        notify_verification_status("complete")

        try:
            while sensor_thread.is_alive() or qr_thread.is_alive():
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Stopping simulation")
            qr_worker.stop()
            sensor_publisher.stop()
            qr_thread.join(timeout=5)
            sensor_thread.join(timeout=15)

    except Exception as e:
        logger.error(f"Error in main simulation: {e}", exc_info=True)
        verification_status = "failed"
        notify_verification_status("failed")

    finally:
        logger.info("Simulation ended")


if __name__ == "__main__":
    main()
