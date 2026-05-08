"""
Arducam QR Code Reader.
Reads QR codes from camera stream and provides Flask streaming.
"""

import glob
import cv2
import threading
import time
from typing import Optional, Dict, Any
from datetime import datetime
from flask import Flask, Response
from flask_cors import CORS
from pyzbar import pyzbar

from digital_twin_framework.sensors.common import SensorBase
from digital_twin_framework.config.settings import ARDUCAM_CONFIG


class ArducamQRReader(SensorBase):
    """
    Arducam QR Code Sensor Reader.
    Detects QR codes from camera feed and provides video streaming via Flask.
    """

    def __init__(self, sensor_id: str = ARDUCAM_CONFIG["sensor_id"], camera_index: int = ARDUCAM_CONFIG["camera_index"]):
        super().__init__(sensor_id, "arducam_qr", "text")
        self.camera_index = camera_index
        self.camera = None
        self.flask_app = None
        self.scanned_data = None
        self.last_scan = None
        self.stream_thread = None
        self.flask_thread = None
        self.on_qr_scan = None  # Optional callback: fn(scan_dict) called when a new QR is detected

    def initialize(self) -> bool:
        """Initialize camera and Flask app."""
        try:
            # Prefer the configured device; fall back to the first available node.
            device_path = f"/dev/video{self.camera_index}"
            if not glob.glob(device_path):
                candidates = sorted(glob.glob("/dev/video[0-9]*"))
                if not candidates:
                    return False
                device_path = candidates[0]
            self.camera = cv2.VideoCapture(device_path)
            if not self.camera.isOpened():
                self.camera.release()
                self.camera = cv2.VideoCapture(self.camera_index)
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, ARDUCAM_CONFIG["frame_width"])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, ARDUCAM_CONFIG["frame_height"])
            if not self.camera.isOpened():
                return False

            self.flask_app = Flask(__name__)
            CORS(self.flask_app)
            self._setup_routes()
            self.is_initialized = True
            return True
        except Exception:
            return False

    def _setup_routes(self):
        """Setup Flask routes for streaming."""
        app = self.flask_app

        @app.route('/')
        def index():
            return "<img src='/video_feed' width='640'>"

        @app.route('/video_feed')
        def video_feed():
            return Response(self.generate_frames(),
                            mimetype='multipart/x-mixed-replace; boundary=frame')

    def generate_frames(self):
        """Generate video frames with QR detection."""
        while self.is_initialized:
            success, frame = self.camera.read()
            if not success:
                break

            barcodes = pyzbar.decode(frame)

            for barcode in barcodes:
                data = barcode.data.decode('utf-8')
                if data != self.scanned_data:
                    self.scanned_data = data
                    self.last_scan = {
                        "id": self.sensor_id,
                        "type": "qr_validate",
                        "timestamp": datetime.now().isoformat(),
                        "qr_code_value": data
                    }
                    print(f"Scanned: {data}")
                    if self.on_qr_scan:
                        self.on_qr_scan(self.last_scan)

                (x, y, w, h) = barcode.rect
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

            ret, buffer = cv2.imencode('.jpg', frame)
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    def read_raw(self) -> Optional[str]:
        """Return last scanned QR code data."""
        return self.scanned_data

    def read(self) -> Optional[Dict[str, Any]]:
        """Return last scan as dict if available."""
        if self.last_scan:
            scan = self.last_scan
            self.last_scan = None  # Reset after reading
            return scan
        return None

    def start_streaming(self):
        """Start Flask streaming in a thread."""
        if not self.is_initialized:
            return
        self.stream_thread = threading.Thread(target=self._run_flask, daemon=True)
        self.stream_thread.start()

    def _run_flask(self):
        """Run Flask app."""
        self.flask_app.run(host=ARDUCAM_CONFIG["flask_host"], port=ARDUCAM_CONFIG["flask_port"], debug=False, use_reloader=False)

    def shutdown(self) -> None:
        """Shutdown camera and threads."""
        self.is_initialized = False
        if self.camera:
            self.camera.release()
        if self.stream_thread:
            self.stream_thread.join(timeout=1)