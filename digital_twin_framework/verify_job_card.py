"""QR scan via live camera, Azure validation round-trip, and SQLite job card update."""

import glob
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime
from enum import Enum, auto
from typing import Optional

import cv2
from dotenv import load_dotenv
from flask import Flask, Response
from flask_cors import CORS
from pyzbar import pyzbar

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from digital_twin_framework.config.settings import ARDUCAM_CONFIG
from digital_twin_framework.publishers.azure.azure_publisher import AzurePublisher
from digital_twin_framework.utils.jobcard_db import init_db, update_job_card_status

# Path to the shared job cards JSON file (same location used by simulate_new.py)
_JOB_CARDS_JSON = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "job_cards.json"))


def _update_job_card_json(job_id: int, part_state: str, status: str, timestamp: str) -> None:
    """Update a job card's part_state/status in job_cards.json after Azure confirmation."""
    if not os.path.exists(_JOB_CARDS_JSON):
        logger.debug("job_cards.json not found — skipping JSON update")
        return
    try:
        with open(_JOB_CARDS_JSON, "r") as f:
            cards = json.load(f)
        for card in cards:
            if card.get("job_id") == job_id:
                card["part_state"] = part_state
                card["status"] = status
                card["timestamp"] = timestamp
                break
        with open(_JOB_CARDS_JSON, "w") as f:
            json.dump(cards, f, indent=2)
        logger.info(f"job_cards.json updated: job_id={job_id} → part_state='{part_state}', status='{status}'")
    except Exception as exc:
        logger.warning(f"Could not update job_cards.json: {exc}")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv()
AZURE_CONN_STRING = os.getenv("AZURE_CONN_STRING")

STREAM_PORT = 5004
RESULT_DISPLAY_SECONDS = 5
C2D_TIMEOUT_SECONDS = 15


class State(Enum):
    IDLE = auto()     # Scanning for QR code
    SENDING = auto()  # Publishing qr_validate to IoT Hub
    WAITING = auto()  # Waiting for C2D reply
    SUCCESS = auto()  # Validation succeeded
    FAILED = auto()   # Validation failed (mismatch / no pending cards)
    ERROR = auto()    # Connection or unexpected error


# BGR text colour, BGR bar colour
_STATE_STYLE = {
    State.IDLE:    ((180, 180, 180), (40,  40,  40)),
    State.SENDING: ((0,   200, 220), (0,   60,  80)),
    State.WAITING: ((0,   180, 230), (0,   50,  80)),
    State.SUCCESS: ((0,   220,   0), (0,   60,   0)),
    State.FAILED:  ((0,   60,  220), (60,   0,   0)),
    State.ERROR:   ((0,   0,   200), (50,   0,   0)),
}

_STATE_LABEL = {
    State.IDLE:    "Scanning for QR code...",
    State.SENDING: "Sending to Azure...",
    State.WAITING: "Waiting for server response...",
    State.SUCCESS: "VALIDATED",
    State.FAILED:  "VALIDATION FAILED",
    State.ERROR:   "ERROR",
}


class JobCardVerifier:
    """
    Orchestrates the live-camera QR scan → Azure round-trip → SQLite update flow,
    streaming the annotated feed as MJPEG over HTTP.
    """

    def __init__(self, connection_string: str) -> None:
        self._state = State.IDLE
        self._state_lock = threading.Lock()

        self._last_scanned: Optional[str] = None
        self._validation_result: Optional[dict] = None
        self._c2d_event = threading.Event()
        self._result_ts: float = 0.0

        AzurePublisher._instance = None
        self._publisher = AzurePublisher(connection_string=connection_string)
        self._publisher.start_c2d_listener(self._on_c2d_message)

        init_db()

        self._flask_app = Flask(__name__)
        CORS(self._flask_app)
        self._setup_routes()

    # Thread-safe state property

    @property
    def state(self) -> State:
        with self._state_lock:
            return self._state

    @state.setter
    def state(self, new_state: State) -> None:
        with self._state_lock:
            self._state = new_state

    # C2D handler — called on the azure-iot-device SDK background thread

    def _on_c2d_message(self, message) -> None:
        try:
            payload = json.loads(message.data.decode("utf-8"))
        except Exception as exc:
            logger.error(f"Could not decode C2D message: {exc}")
            return

        if payload.get("event_type") == "qr_validation_result":
            self._validation_result = payload
            self._c2d_event.set()
            logger.info(f"C2D received: {payload}")

    # Validation round-trip (runs in a daemon thread per scan)

    def _validate_async(self, qr_value: str) -> None:
        self.state = State.SENDING
        try:
            self._publisher.publish(
                {
                    "type": "qr_validate",
                    "qr_code_value": qr_value,
                    "timestamp": datetime.now().isoformat(),
                }
            )
            logger.info(f"qr_validate sent for '{qr_value}'")
        except Exception as exc:
            logger.error(f"Failed to send IoT message: {exc}")
            self._validation_result = {"message": str(exc)}
            self.state = State.ERROR
            self._result_ts = time.time()
            return

        self.state = State.WAITING
        self._c2d_event.clear()
        arrived = self._c2d_event.wait(timeout=C2D_TIMEOUT_SECONDS)

        if not arrived:
            logger.warning("C2D timeout — no response from Function App")
            self._validation_result = {
                "status": "error",
                "message": f"No response from server after {C2D_TIMEOUT_SECONDS}s",
            }
            self.state = State.FAILED
            self._result_ts = time.time()
            return

        result = self._validation_result
        ts = datetime.now().isoformat()
        if result.get("status") == "success":
            try:
                job_id = int(result["job_id"])
                update_job_card_status(
                    job_id=job_id,
                    part_state="validated",
                    timestamp=ts,
                )
                logger.info(f"SQLite updated: job_id={job_id} → part_state='validated'")
                _update_job_card_json(job_id, part_state="validated", status="validated", timestamp=ts)
            except (KeyError, TypeError, ValueError) as exc:
                logger.error(f"Could not update SQLite — bad job_id in response: {exc}")
            self.state = State.SUCCESS
        else:
            try:
                job_id = int(result.get("job_id", 0))
                if job_id:
                    _update_job_card_json(job_id, part_state="failed", status="failed", timestamp=ts)
            except (TypeError, ValueError):
                pass
            self.state = State.FAILED

        self._result_ts = time.time()

    # Flask routes

    def _setup_routes(self) -> None:
        app = self._flask_app

        @app.route("/")
        def index():
            return (
                "<html><body style='margin:0;background:#111'>"
                "<img src='/video_feed' style='width:100%;max-width:800px'>"
                "</body></html>"
            )

        @app.route("/video_feed")
        def video_feed():
            return Response(
                self._generate_frames(),
                mimetype="multipart/x-mixed-replace; boundary=frame",
            )

    # MJPEG frame generator — runs inside Flask's response thread

    def _generate_frames(self):
        camera = self._open_camera()
        if camera is None:
            logger.error("Could not open camera in stream generator")
            return

        try:
            while True:
                ret, frame = camera.read()
                if not ret:
                    time.sleep(0.05)
                    continue

                current_state = self.state

                # Auto-reset to IDLE after displaying result
                if current_state in (State.SUCCESS, State.FAILED, State.ERROR):
                    if time.time() - self._result_ts >= RESULT_DISPLAY_SECONDS:
                        self._last_scanned = None
                        self._validation_result = None
                        self.state = State.IDLE
                        current_state = State.IDLE

                # QR detection only while idle
                if current_state == State.IDLE:
                    barcodes = pyzbar.decode(frame)
                    for barcode in barcodes:
                        qr_value = barcode.data.decode("utf-8")

                        x, y, w, h = barcode.rect
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 220, 0), 2)
                        cv2.putText(
                            frame, qr_value[:50],
                            (x, max(y - 8, 12)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 0), 1, cv2.LINE_AA,
                        )

                        if qr_value != self._last_scanned:
                            self._last_scanned = qr_value
                            threading.Thread(
                                target=self._validate_async,
                                args=(qr_value,),
                                daemon=True,
                            ).start()
                            break

                self._draw_overlay(frame, current_state)

                ret, buffer = cv2.imencode(".jpg", frame)
                if not ret:
                    continue

                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + buffer.tobytes()
                    + b"\r\n"
                )

        finally:
            camera.release()

    # Entry point

    def run(self) -> None:
        logger.info(f"Starting MJPEG stream on http://0.0.0.0:{STREAM_PORT}/")
        logger.info("Press Ctrl+C to stop.")
        try:
            self._flask_app.run(
                host="0.0.0.0",
                port=STREAM_PORT,
                debug=False,
                use_reloader=False,
                threaded=True,
            )
        except KeyboardInterrupt:
            pass
        finally:
            self._publisher.disconnect()
            logger.info("Verifier shut down cleanly.")

    # Helpers

    def _open_camera(self) -> Optional[cv2.VideoCapture]:
        device_path = f"/dev/video{ARDUCAM_CONFIG['camera_index']}"
        if not glob.glob(device_path):
            candidates = sorted(glob.glob("/dev/video[0-9]*"))
            device_path = candidates[0] if candidates else device_path

        cam = cv2.VideoCapture(device_path)
        if not cam.isOpened():
            cam.release()
            cam = cv2.VideoCapture(ARDUCAM_CONFIG["camera_index"])
        if not cam.isOpened():
            return None

        cam.set(cv2.CAP_PROP_FRAME_WIDTH, ARDUCAM_CONFIG["frame_width"])
        cam.set(cv2.CAP_PROP_FRAME_HEIGHT, ARDUCAM_CONFIG["frame_height"])
        return cam

    def _draw_overlay(self, frame, state: State) -> None:
        h, w = frame.shape[:2]
        text_colour, bar_colour = _STATE_STYLE.get(state, ((200, 200, 200), (40, 40, 40)))
        label = _STATE_LABEL.get(state, "")

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 44), bar_colour, -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
        cv2.putText(
            frame, label, (12, 30),
            cv2.FONT_HERSHEY_SIMPLEX, 0.85, text_colour, 2, cv2.LINE_AA,
        )

        if state in (State.SUCCESS, State.FAILED) and self._validation_result:
            r = self._validation_result
            lines = [
                f"Scanned:  {r.get('scanned_qr', '-')}",
                f"Expected: {r.get('expected_qr', '-')}",
                f"Job ID:   {r.get('job_id', '-')}",
                r.get("message", ""),
            ]
            y = 70
            for line in lines:
                if line:
                    cv2.putText(
                        frame, line, (12, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_colour, 1, cv2.LINE_AA,
                    )
                    y += 28

        if state == State.ERROR and self._validation_result:
            cv2.putText(
                frame,
                self._validation_result.get("message", "Unknown error"),
                (12, 70),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_colour, 1, cv2.LINE_AA,
            )


if __name__ == "__main__":
    if not AZURE_CONN_STRING:
        logger.error("AZURE_CONN_STRING not found. Set it in your .env file or environment.")
        sys.exit(1)

    verifier = JobCardVerifier(connection_string=AZURE_CONN_STRING)
    verifier.run()
