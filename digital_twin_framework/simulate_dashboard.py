"""
Simulate Dashboard API Server
Provides WebSocket streams for real-time sensor data and REST APIs for static data.
"""

import logging
import json
import time
import threading
import os
from typing import Optional, Dict, Any
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

from digital_twin_framework.utils import LoggerSetup
from digital_twin_framework.sensors.ds18b20 import DS18B20Reader
from digital_twin_framework.sensors.arducam import ArducamQRReader
from digital_twin_framework.processors.filtering import EMAFilter
from digital_twin_framework.config.settings import DS18B20_CONFIG, EMA_CONFIG, ARDUCAM_CONFIG
from digital_twin_framework.sensors.adxl345.reader import ADXL345Reader
from digital_twin_framework.publishers.azure import AzurePublisher

# Load environment variables
load_dotenv()
azure_conn_string = os.getenv("AZURE_CONN_STRING")

# Configure logging
logger = LoggerSetup.configure("simulate_dashboard")

# Initialize Flask-SocketIO
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

class DashboardSimulator:
    """
    Simulator for dashboard API with WebSocket and REST endpoints.
    """

    def __init__(self):
        self.app = app
        self.socketio = socketio

        # Initialize sensors
        self.temp_sensor = DS18B20Reader(
            sensor_path=DS18B20_CONFIG["sensor_path"],
            sensor_id=DS18B20_CONFIG["sensor_id"],
            max_retries=DS18B20_CONFIG["max_retries"],
            retry_delay=DS18B20_CONFIG["retry_delay"],
        )

        self.filter = EMAFilter(
            alpha=EMA_CONFIG["alpha"],
            window_size=EMA_CONFIG["window_size"],
        )

        self.qr_reader = ArducamQRReader()
        self.vib_reader = ADXL345Reader()

        self.initialized = False
        self.running = False
        self.thread = None

        # Setup routes
        self._setup_routes()

    def initialize(self) -> bool:
        """Initialize all sensors."""
        try:
            if not self.temp_sensor.initialize():
                logger.error("Failed to initialize DS18B20 sensor")
                return False

            if not self.qr_reader.initialize():
                logger.error("Failed to initialize Arducam QR reader")
                return False

            if not self.vib_reader.initialize():
                logger.error("Failed to initialize ADXL345 accelerometer reader")
                return False

            self.initialized = True
            logger.info("Dashboard simulator initialized")
            return True
        except Exception as e:
            logger.error(f"Error initializing simulator: {e}")
            return False

    def _setup_routes(self):
        """Setup Flask routes."""

        @self.app.route('/api/logs', methods=['GET'])
        def get_logs():
            """Get all logs."""
            # For now, return dummy logs. In production, read from log files.
            logs = [
                {"id": 1, "timestamp": "2023-10-01 15:00:00", "message": "System started", "level": "info"},
                {"id": 2, "timestamp": "2023-10-01 15:05:00", "message": "Temperature sensor initialized", "level": "info"},
                {"id": 3, "timestamp": "2023-10-01 15:10:00", "message": "Vibration data received", "level": "info"},
            ]
            return jsonify(logs)

        @self.app.route('/api/digital-twins', methods=['GET'])
        def get_digital_twins():
            """Get digital twins from Azure (commented out)."""
            # TODO: Implement Azure Digital Twins query
            # This would query Azure Digital Twins API to get twin data
            # For now, return placeholder
            twins = [
                {"id": "twin1", "name": "Sensor 1", "type": "temperature"},
                {"id": "twin2", "name": "Actuator 1", "type": "vibration"},
            ]
            return jsonify(twins)

        @self.app.route('/api/start-livestream', methods=['POST'])
        def start_livestream():
            """Start camera livestream."""
            try:
                self.qr_reader.start_streaming()
                # Return the stream URL
                stream_url = f"http://{ARDUCAM_CONFIG['flask_host']}:{ARDUCAM_CONFIG['flask_port']}/video_feed"
                return jsonify({"status": "started", "stream_url": stream_url})
            except Exception as e:
                logger.error(f"Error starting livestream: {e}")
                return jsonify({"status": "error", "message": str(e)}), 500

    def read_and_emit(self):
        """Read sensors and emit data via WebSocket."""
        while self.running:
            try:
                # Read temperature
                temp_reading = self.temp_sensor.read()
                if temp_reading:
                    # Apply filter
                    filtered_temp = self.filter.filter(temp_reading.value)

                    # Format for frontend
                    temp_data = {
                        "time": temp_reading.timestamp.isoformat(),
                        "value": filtered_temp,  # Use filtered value
                        "type": "temp"
                    }
                    self.socketio.emit('temperature', temp_data)
                    logger.debug(f"Emitted temperature: {temp_data}")

                # Read vibration
                vib_reading = self.vib_reader.read()
                if vib_reading:
                    # Format for frontend
                    vib_data = {
                        "time": vib_reading["timestamp"],
                        "value": vib_reading["root_mean_square"],
                        "type": "vibration"
                    }
                    self.socketio.emit('vibration', vib_data)
                    logger.debug(f"Emitted vibration: {vib_data}")

                time.sleep(1)  # Read every second

            except Exception as e:
                logger.error(f"Error in read loop: {e}")
                time.sleep(1)

    def start(self):
        """Start the simulator."""
        if not self.initialized:
            if not self.initialize():
                return False

        self.running = True
        self.thread = threading.Thread(target=self.read_and_emit, daemon=True)
        self.thread.start()

        logger.info("Dashboard simulator started")
        return True

    def stop(self):
        """Stop the simulator."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        logger.info("Dashboard simulator stopped")

def main():
    """Main function to run the dashboard simulator."""
    simulator = DashboardSimulator()

    if not simulator.start():
        logger.error("Failed to start simulator")
        return

    try:
        # Run Flask-SocketIO server
        socketio.run(app, host='0.0.0.0', port=5002, debug=False)
    except KeyboardInterrupt:
        logger.info("Stopping simulator")
    finally:
        simulator.stop()

if __name__ == "__main__":
    main()