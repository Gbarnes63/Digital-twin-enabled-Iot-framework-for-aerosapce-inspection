import json
import logging
from azure.iot.device import IoTHubDeviceClient, Message

logger = logging.getLogger(__name__)


class AzurePublisher:
    """
    Publisher class for sending sensor data to Azure IoT Hub with automatic reconnection.
    Implements singleton pattern to prevent multiple simultaneous connections.
    """
    
    _instance = None
    _connection_string = None
    
    def __new__(cls, connection_string: str = None):
        """Singleton pattern: return single instance for same connection string."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._connection_string = connection_string
            cls._instance._initialize(connection_string)
        return cls._instance
    
    def _initialize(self, connection_string: str):
        """Initialize the Azure Publisher with IoT Hub connection string."""
        self.connection_string = connection_string
        self.client = None
        self.is_connected = False
        self._connect()
    
    def _connect(self) -> bool:
        """Establish connection to Azure IoT Hub with error handling."""
        try:
            if self.client is None:
                self.client = IoTHubDeviceClient.create_from_connection_string(
                    self.connection_string
                )
            
            if not self.is_connected:
                self.client.connect()
                self.is_connected = True
                # print("Azure IoT Hub client connected successfully.")
                return True
        except Exception as e:
            logger.error(f"Failed to connect to Azure IoT Hub: {e}")
            self.is_connected = False
            return False
    
    def publish(self, payload: dict) -> None:
        """
        Publish a message to Azure IoT Hub with automatic reconnection.
        
        Args:
            payload: Dictionary payload to send
        """
        try:
            # Attempt reconnect if disconnected
            if not self.is_connected:
                if not self._connect():
                    logger.error("Unable to reconnect to Azure IoT Hub")
                    return
            
            message = Message(json.dumps(payload))
            message.content_encoding = "utf-8"
            message.content_type = "application/json"
            self.client.send_message(message)
            # print(f"Published to Azure IoT Hub: {json.dumps(payload)}")
        except Exception as e:
            logger.error(f"Failed to publish message: {e}")
            self.is_connected = False
    
    def start_c2d_listener(self, callback) -> None:
        """Register a callback invoked when a Cloud-to-Device message arrives.

        The callback receives one argument: the raw azure.iot.device.Message object.
        Access the payload via message.data (bytes).
        """
        if not self.client:
            logger.error("Cannot register C2D handler: IoT Hub client not initialized")
            return
        self.client.on_message_received = callback
        logger.info("C2D message listener registered")

    def disconnect(self) -> None:
        """Disconnect from Azure IoT Hub."""
        try:
            if self.client and self.is_connected:
                self.client.disconnect()
                self.is_connected = False
                # print("Azure IoT Hub client disconnected.")
        except Exception as e:
            logger.error(f"Error during disconnect: {e}")