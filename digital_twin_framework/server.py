"""
DT Framework backend server.
Runs REST API on port 5001 with Azure Digital Twins SDK integration.
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from digital_twin_framework.sensors.arducam.reader import ArducamQRReader
from digital_twin_framework.publishers.azure import AzurePublisher

from azure.digitaltwins.core import DigitalTwinsClient
from azure.identity import DefaultAzureCredential
from azure.core.exceptions import ResourceNotFoundError
import socketio
from aiohttp import web
from aiohttp_cors import setup, ResourceOptions
from dotenv import load_dotenv
from digital_twin_framework.utils import jobcard_db

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Azure Digital Twins client setup

adt_client = None
sensor_data_store = {}  # In-memory store for recent sensor readings
current_job = {}  # Track the current active job card
verification_status = "no_job"  # Track the current verification status (no_job, pending, scanning, validated, complete, failed)
arducam_reader = None  # Global ArducamQRReader instance for livestream
azure_publisher = None  # Global AzurePublisher instance for D2C/C2D
_validation_results = {}  # job_id -> result payload, consumed once by GET endpoint

def initialize_adt_client():
    """Initialize Azure Digital Twins client from environment variables"""
    global adt_client
    try:
        adt_url = os.getenv('ADT_SERVICE_URL')
        if not adt_url:
            logger.warning("ADT_SERVICE_URL not set - ADT operations will be mocked")
            return False
        
        credential = DefaultAzureCredential()
        adt_client = DigitalTwinsClient(adt_url, credential)
        logger.info(f"Connected to Azure Digital Twins: {adt_url}")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize ADT client: {e}")
        return False


_JOB_CARDS_PATH = os.path.join(os.path.dirname(__file__), '..', 'job_cards.json')


def load_job_cards():
    """Load job cards from the local JSON file."""
    try:
        with open(_JOB_CARDS_PATH, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load job_cards.json: {e}")
        return []


def get_next_pending_job():
    """Return the pending job card with the lowest shelf_position."""
    cards = load_job_cards()
    pending = [c for c in cards if c.get('part_state') == 'pending']
    if not pending:
        return None
    return min(pending, key=lambda c: c.get('shelf_position', float('inf')))


def normalize_twin_id(raw_id):
    """Normalize twin ID following the Function App pattern"""
    if not raw_id:
        return "unknown"
    return str(raw_id).strip().lower().replace(" ", "-").replace("_", "-")


async def update_or_create_twin(twin_id, model_id, properties):
    """Update or create a digital twin with the given properties"""
    try:
        if not adt_client:
            logger.warning(f"ADT client not initialized - skipping twin update for {twin_id}")
            return False
        
        # Try to get existing twin
        try:
            existing_twin = await asyncio.to_thread(adt_client.get_digital_twin, twin_id)
            # Twin exists, update it using JSON patch format
            patch = []
            for key, value in properties.items():
                patch.append({"op": "add", "path": f"/{key}", "value": value})
            
            await asyncio.to_thread(adt_client.update_digital_twin, twin_id, patch)
            logger.info(f"Updated twin '{twin_id}'")
            return True
            
        except ResourceNotFoundError:
            # Twin doesn't exist, create it
            new_twin = {
                "$metadata": {
                    "$model": model_id
                }
            }
            new_twin.update(properties)
            
            await asyncio.to_thread(adt_client.upsert_digital_twin, twin_id, new_twin)
            logger.info(f"Created twin '{twin_id}' with model '{model_id}'")
            return True
            
    except Exception as e:
        logger.error(f"Failed to update/create twin '{twin_id}': {e}")
        return False


async def query_twin(twin_id):
    """Query a single twin from ADT"""
    try:
        if not adt_client:
            logger.warning(f"ADT client not initialized - returning mock data for {twin_id}")
            # Return mock data
            return {
                "id": twin_id,
                "part_state": "pending",
                "job_id": 1001,
                "part_id": 2001,
                "shelf_position": 1,
                "timestamp": datetime.utcnow().isoformat() + "Z"
            }
        
        twin = await asyncio.to_thread(adt_client.get_digital_twin, twin_id)
        logger.info(f"Retrieved twin '{twin_id}'")
        return dict(twin.items()) if hasattr(twin, 'items') else twin
    except ResourceNotFoundError:
        logger.warning(f"Twin '{twin_id}' not found in ADT")
        return None
    except Exception as e:
        logger.error(f"Failed to query twin '{twin_id}': {e}")
        return None


# Socket.IO server
sio = socketio.AsyncServer(
    async_mode='aiohttp',
    cors_allowed_origins='*'
)

# App for Socket.IO
socket_app = web.Application()
sio.attach(socket_app)


# REST API endpoints

async def get_logs(request):
    """GET /api/logs - Return log entries"""
    logs = [
        {
            "id": 1,
            "timestamp": "2025-01-15T10:00:00Z",
            "message": "System started",
            "level": "info"
        },
        {
            "id": 2,
            "timestamp": "2025-01-15T10:05:00Z",
            "message": "Connected to Azure IoT Hub",
            "level": "info"
        },
        {
            "id": 3,
            "timestamp": "2025-01-15T10:10:00Z",
            "message": "Job card processing started",
            "level": "info"
        }
    ]
    return web.json_response(logs)


async def handle_job_card(request):
    """POST /api/job-card - Receive and process job card data"""
    try:
        payload = await request.json()
        logger.info(f"Received job card: {payload}")
        
        # Extract fields from payload (following Function App pattern)
        job_id = payload.get("job_id")
        part_id = payload.get("part_id")
        part_state = payload.get("part_state", "pending")
        status = payload.get("status", "open")
        shelf_position = payload.get("shelf_position")
        serial_number = payload.get("serial_number")
        customer_name = payload.get("customer_name")
        timestamp = payload.get("timestamp", datetime.utcnow().isoformat() + "Z")
        
        # Create/update job card twin (following Function App naming: jc_{id})
        job_card_id = normalize_twin_id(f"jc_{payload.get('id', job_id)}")
        model_id = "dtmi:com:example:JobCard;1"
        
        properties = {
            "timestamp": timestamp,
            "job_id": job_id,
            "part_id": part_id,
            "shelf_position": shelf_position,
            "serial_number": serial_number,
            "customer_name": customer_name,
            "part_state": part_state,
            "status": status,
            "created_by": payload.get("created_by", "simulate.py"),
            "date_created": payload.get("date_created", datetime.utcnow().isoformat()[:10])
        }
        
        # Update ADT
        await update_or_create_twin(job_card_id, model_id, properties)
        
        # Create relationship to HQ (following Function App pattern)
        hq_twin_id = "AddQual-HQ"
        try:
            if adt_client:
                rel = {
                    "$targetId": job_card_id,
                    "$relationshipName": "rel_has_jobcard"
                }
                
                await asyncio.to_thread(
                    adt_client.upsert_relationship,
                    hq_twin_id,
                    f"{hq_twin_id}-to-{job_card_id}",
                    rel
                )
                logger.info(f"Created relationship: {hq_twin_id} --[rel_has_jobcard]--> {job_card_id}")
        except Exception as e:
            logger.warning(f"Failed to create relationship: {e}")
        # Persist to local job_cards.db for backend/frontend use
        try:
            jobcard_db.upsert_job_card(properties)
        except Exception as e:
            logger.warning(f"Failed to persist job card to local DB: {e}")
        
        # Broadcast job card update over Socket.IO
        await sio.emit('job_card_update', {
            'job_id': job_id,
            **properties
        })
        
        return web.json_response({"status": "success", "twin_id": job_card_id})
    
    except Exception as e:
        logger.error(f"Error handling job card: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=400)


async def query_job_card(request):
    """GET /api/job-card/{job_id} - Query job card state from ADT"""
    try:
        job_id = request.match_info.get('job_id')
        # First attempt to read from local DB
        try:
            job_id_int = int(job_id)
            jb = jobcard_db.get_job_card(job_id_int)
            if jb:
                return web.json_response({
                    "id": f"jc_{jb.get('job_id')}",
                    "job_id": jb.get('job_id'),
                    "part_state": jb.get('part_state'),
                    "status": jb.get('status'),
                    "customer_name": jb.get('customer_name'),
                    "shelf_position": jb.get('shelf_position'),
                    "timestamp": jb.get('timestamp')
                })
        except Exception:
            # ignore DB lookup errors and fall through to ADT query
            pass
        
        if adt_client:
            # Query ADT for the twin where job_id matches
            query = f"SELECT * FROM DIGITALTWINS T WHERE T.job_id = {job_id}"
            query_iterable = await asyncio.to_thread(adt_client.query_twins, query)
            
            results = []
            async for item in query_iterable: # Handle async iterator if using async client, else use list(query_iterable)
                results.append(item)

            print(results)
            
            if results:
                res = results[0]
                return web.json_response({
                    "id": res.get("$dtId"),
                    "job_id": res.get("job_id"),
                    "part_state": res.get("part_state"),
                    "status": res.get("status"),
                    "customer_name": res.get("customer_name"),
                    "shelf_position": res.get("shelf_position"),
                    "timestamp": res.get("timestamp")
                })

        # Fallback to internal tracker if ADT fails or is mocked
        return web.json_response(current_job if current_job else {"error": "Not found"}, status=404 if not current_job else 200)
    
    except Exception as e:
        logger.error(f"Error: {e}")
        return web.json_response({"error": str(e)}, status=500)


async def handle_sensor_reading(request):
    """POST /api/sensor-reading - Receive sensor data"""
    try:
        payload = await request.json()
        logger.info(f"Received sensor reading: type={payload.get('type')}")
        
        job_id = payload.get("job_id")
        sensor_type = payload.get("type")
        timestamp = payload.get("timestamp", datetime.utcnow().isoformat() + "Z")
        
        # Store sensor data in memory for querying
        if job_id not in sensor_data_store:
            sensor_data_store[job_id] = {"temperature": [], "vibration": []}
        
        if sensor_type == "temperature":
            temp_value = payload.get("value")
            sensor_data_store[job_id]["temperature"].append({
                "value": temp_value,
                "timestamp": timestamp
            })
            logger.info(f"Stored temperature reading for job {job_id}: {temp_value}°C")
        
        elif sensor_type == "vibration":
            rms_value = payload.get("rms")
            sensor_data_store[job_id]["vibration"].append({
                "x": payload.get("x"),
                "y": payload.get("y"),
                "z": payload.get("z"),
                "rms": rms_value,
                "timestamp": timestamp
            })
            logger.info(f"Stored vibration reading for job {job_id}: RMS {rms_value}")
        
        # Broadcast sensor update over Socket.IO
        emit_data = {
            'job_id': job_id,
            'type': sensor_type,
            'data': payload
        }
        logger.info(f"Emitting socket event: {sensor_type} for job {job_id}")
        await sio.emit('sensor_update', emit_data)
        
        return web.json_response({"status": "success"})
    
    except Exception as e:
        logger.error(f"Error handling sensor reading: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=400)


async def query_sensor_data(request):
    """GET /api/sensor-data/{job_id} - Query sensor data"""
    try:
        job_id = int(request.match_info.get('job_id'))
        logger.info(f"Querying sensor data for job {job_id}")
        
        if job_id in sensor_data_store:
            data = sensor_data_store[job_id]
            return web.json_response({
                "job_id": job_id,
                "temperature": data.get("temperature", []),
                "vibration": data.get("vibration", [])
            })
        
        # No data found, return empty
        return web.json_response({
            "job_id": job_id,
            "temperature": [],
            "vibration": []
        })
    
    except Exception as e:
        logger.error(f"Error querying sensor data: {e}")
        return web.json_response({"error": str(e)}, status=400)


async def get_digital_twins(request):
    """GET /api/digital-twins - Return all digital twins"""
    twins = [
        {
            "id": "AddQual-HQ",
            "modelId": "dtmi:example:HQ;1",
            "properties": {"name": "AddQual HQ"},
        },
        {
            "id": "addqual-shelf-1",
            "modelId": "dtmi:example:Shelf;1",
            "properties": {"name": "Shelf 1"},
        }
    ]
    return web.json_response(twins)


async def get_digital_twin(request):
    """GET /api/digital-twins/{twin_id} - Return a single twin"""
    twin_id = request.match_info.get('twin_id')
    twin_data = await query_twin(twin_id)
    
    if twin_data:
        return web.json_response(twin_data)
    else:
        return web.json_response(
            {"id": twin_id, "error": "Not found"},
            status=404
        )


async def start_livestream(request):
    """POST /api/start-livestream - Start camera livestream"""
    try:
        cam = ArducamQRReader()
        if not cam.initialize():
            return web.json_response({"status": "error", "message": "Failed to initialize camera"}, status=500)
        cam.start_streaming()
        return web.json_response({
            "status": "started",
            "stream_url": "http://192.168.200.32:5003/"
        })
    except Exception as e:
        logger.error(f"Failed to start livestream: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=500)


async def get_current_job(request):
    """GET /api/current-job - Return the pending job with the lowest shelf position from job_cards.json"""
    job = get_next_pending_job()
    if job:
        return web.json_response(job)
    return web.json_response({"error": "No pending job found"}, status=404)


async def set_current_job(request):
    """POST /api/current-job - Set the current active job card"""
    global current_job
    try:
        payload = await request.json()
        current_job = payload
        logger.info(f"Current job set to: {payload.get('job_id')}")
        return web.json_response({"status": "success"})
    except Exception as e:
        logger.error(f"Error setting current job: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=400)


async def handle_verification_status(request):
    """POST /api/verification-status - Receive and broadcast verification status"""
    global verification_status
    try:
        payload = await request.json()
        status = payload.get('status', 'unknown')
        
        verification_status = status
        logger.info(f"Verification status updated: {status}")
        
        # Broadcast to all connected WebSocket clients
        await sio.emit('verification_status_update', {
            'status': status,
            'timestamp': payload.get('timestamp', datetime.utcnow().isoformat() + "Z")
        }, skip_sid=None)
        
        return web.json_response({"status": "success"})
    except Exception as e:
        logger.error(f"Error handling verification status: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=400)


async def get_verification_status(request):
    """GET /api/verification-status - Get current verification status"""
    global verification_status
    return web.json_response({
        "status": verification_status,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    })


async def start_livestream_endpoint(request):
    """POST /api/video/start - Start camera livestream"""
    global arducam_reader
    try:
        if arducam_reader is None:
            arducam_reader = ArducamQRReader()
            if not arducam_reader.initialize():
                return web.json_response({"status": "error", "message": "Failed to initialize camera"}, status=500)
            arducam_reader.start_streaming()
            logger.info("Livestream started")

            if azure_publisher:
                def _publish_qr_validate(scan):
                    azure_publisher.publish({
                        "type": "qr_validate",
                        "id": scan["id"],
                        "timestamp": scan["timestamp"],
                        "qr_code_value": scan["qr_code_value"],
                    })
                    logger.info(f"QR validate sent to IoT Hub: {scan['qr_code_value']}")
                arducam_reader.on_qr_scan = _publish_qr_validate
        
        return web.json_response({
            "status": "started",
            "stream_url": "http://10.255.255.2:5003/video_feed",
            "message": "Camera livestream is now active"
        })
    except Exception as e:
        logger.error(f"Error starting livestream: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=500)


async def stop_livestream_endpoint(request):
    """POST /api/video/stop - Stop camera livestream"""
    global arducam_reader
    try:
        if arducam_reader is not None:
            arducam_reader.shutdown()
            arducam_reader = None
            logger.info("Livestream stopped")
        
        return web.json_response({
            "status": "stopped",
            "message": "Camera livestream is now inactive"
        })
    except Exception as e:
        logger.error(f"Error stopping livestream: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=500)


async def video_feed(request):
    """GET /api/video/feed - Stream video frames as MJPEG"""
    global arducam_reader
    try:
        if arducam_reader is None or not arducam_reader.is_initialized:
            return web.Response(text="Camera not initialized", status=503)
        
        response = web.StreamResponse(
            status=200,
            headers={
                'Content-Type': 'multipart/x-mixed-replace; boundary=frame',
                'Cache-Control': 'no-cache, no-store, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0',
            }
        )
        await response.prepare(request)
        
        # Stream frames from the camera
        try:
            for frame_data in arducam_reader.generate_frames():
                await response.write(frame_data)
        except GeneratorExit:
            logger.debug("Client disconnected from video feed")
        except Exception as e:
            logger.error(f"Error during streaming: {e}")
        finally:
            await response.write_eof()
        
        return response
    except Exception as e:
        logger.error(f"Error starting video feed: {e}")
        return web.Response(text=str(e), status=500)


def _set_current_job_internal(job_data):
    """Set the current active job from internal code (not a request handler)."""
    global current_job
    current_job = job_data
    logger.info(f"Set current job: {job_data.get('job_id')}")


async def proxy_iot_publish(request):
    """POST /api/iot/publish - Proxy D2C message to IoT Hub on behalf of simulate_new.py"""
    try:
        payload = await request.json()
        if not azure_publisher:
            return web.json_response({"status": "error", "message": "IoT Hub publisher not available"}, status=503)
        azure_publisher.publish(payload)
        logger.info(f"Proxied IoT Hub message: type={payload.get('type')}")
        return web.json_response({"status": "ok"})
    except Exception as e:
        logger.error(f"Error proxying IoT message: {e}")
        return web.json_response({"status": "error", "message": str(e)}, status=500)


async def get_validation_result(request):
    """GET /api/qr-validation-result?job_id=... - Consume latest validation result for a job"""
    job_id = request.rel_url.query.get('job_id', '')
    result = _validation_results.pop(job_id, None)
    if result:
        return web.json_response(result)
    return web.json_response({"status": "pending"})


# Socket.IO event handlers

@sio.event
async def connect(sid, environ):
    """Handle Socket.IO client connection"""
    logger.info(f"Client {sid} connected")


@sio.event
async def disconnect(sid):
    """Handle Socket.IO client disconnection"""
    logger.info(f"Client {sid} disconnected")


@sio.on('*')
async def catch_all(event, sid, data):
    """Catch all events and broadcast to other clients"""
    logger.info(f"Event: {event}, Data: {data}")
    await sio.emit(event, data, skip_sid=sid)


# REST API app setup

async def create_api_app():
    """Create REST API app"""
    app = web.Application()
    
    # Setup CORS
    cors = setup(app, defaults={
        "*": ResourceOptions(
            allow_credentials=True,
            expose_headers="*",
            allow_headers="*"
        )
    })
    
    # Add routes
    app.router.add_get('/api/logs', get_logs)
    app.router.add_get('/api/digital-twins', get_digital_twins)
    app.router.add_get('/api/digital-twins/{twin_id}', get_digital_twin)
    app.router.add_get('/api/current-job', get_current_job)
    app.router.add_post('/api/current-job', set_current_job)
    app.router.add_post('/api/start-livestream', start_livestream)
    
    # New routes for job cards and sensor data
    app.router.add_post('/api/job-card', handle_job_card)
    app.router.add_get('/api/job-card/{job_id}', query_job_card)
    app.router.add_post('/api/sensor-reading', handle_sensor_reading)
    app.router.add_get('/api/sensor-data/{job_id}', query_sensor_data)
    
    # Verification status routes
    app.router.add_post('/api/verification-status', handle_verification_status)
    app.router.add_get('/api/verification-status', get_verification_status)

    # IoT Hub proxy routes (used by simulate_new.py to avoid competing connections)
    app.router.add_post('/api/iot/publish', proxy_iot_publish)
    app.router.add_get('/api/qr-validation-result', get_validation_result)
    
    # Video streaming routes
    app.router.add_post('/api/video/start', start_livestream_endpoint)
    app.router.add_post('/api/video/stop', stop_livestream_endpoint)
    app.router.add_get('/api/video/feed', video_feed)
    
    # Add CORS to routes
    for route in list(app.router.routes()):
        cors.add(route)
    
    return app


async def main():
    """Main entry point"""
    logger.info("Starting DT Framework server...")
    
    # Initialize ADT client
    initialize_adt_client()
    # Ensure local job_cards DB exists
    try:
        jobcard_db.init_db()
        logger.info("Initialized local job_cards.db")
    except Exception as e:
        logger.warning(f"Could not initialize job_cards.db: {e}")
    
    # Initialize Azure publisher and C2D listener
    global azure_publisher
    conn_str = os.getenv('AZURE_CONN_STRING', '').strip('"')
    if conn_str:
        try:
            event_loop = asyncio.get_event_loop()
            azure_publisher = AzurePublisher(connection_string=conn_str)

            def _on_c2d_message(message):
                try:
                    data = json.loads(message.data.decode('utf-8'))
                    if data.get('event_type') == 'qr_validation_result':
                        job_id = str(data.get('job_id', ''))
                        if job_id:
                            _validation_results[job_id] = data
                        asyncio.run_coroutine_threadsafe(
                            sio.emit('qr_validation_result', data),
                            event_loop
                        )
                        logger.info(f"QR validation result forwarded to frontend: status={data.get('status')}")
                except Exception as exc:
                    logger.error(f"Error handling C2D message: {exc}")

            azure_publisher.start_c2d_listener(_on_c2d_message)
            logger.info("Azure IoT Hub publisher and C2D listener ready")
        except Exception as e:
            logger.warning(f"Azure publisher not available: {e}")
    else:
        logger.warning("AZURE_CONN_STRING not set — QR validation will not reach IoT Hub")

    # Create REST API app
    api_app = await create_api_app()
    
    # Start REST API server on port 5001
    api_runner = web.AppRunner(api_app)
    await api_runner.setup()
    api_site = web.TCPSite(api_runner, '0.0.0.0', 5001)
    await api_site.start()
    logger.info("REST API server started on http://0.0.0.0:5001")
    
    # Start Socket.IO server on port 5002
    socket_runner = web.AppRunner(socket_app)
    await socket_runner.setup()
    socket_site = web.TCPSite(socket_runner, '0.0.0.0', 5002)
    await socket_site.start()
    logger.info("Socket.IO server started on http://localhost:5002")
    
    logger.info("DT Framework server ready")
    logger.info("  Socket.IO: http://localhost:5002")
    logger.info("  REST API:  http://localhost:5001")
    
    # Keep running
    try:
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        await api_runner.cleanup()
        await socket_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())