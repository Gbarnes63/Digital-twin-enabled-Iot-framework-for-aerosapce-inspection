"""JSON output helper for sensor messages."""

import json
from datetime import datetime
from typing import Any, Dict, Optional


def format_message(level: str, sensor_type: str, sensor_id: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "timestamp": str(datetime.utcnow().isoformat() + "Z"),
        "level": level,
        "sensor_type": sensor_type,
        "sensor_id": sensor_id,
        "data": data if data is not None else None,
    }


def print_json(level: str, sensor_type: str, sensor_id: str, data: Optional[Dict[str, Any]] = None) -> None:
    """Print sensor message as indented JSON to stdout."""
    msg = format_message(level, sensor_type, sensor_id, data)
    # print(json.dumps(msg, indent=4))
