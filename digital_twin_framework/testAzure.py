import json
import time
from azure.iot.device import IoTHubDeviceClient, Message

# Paste your Primary Connection String here
CONNECTION_STRING = "HostName=DT-AQ.azure-devices.net;DeviceId=DT_AQ_PI;SharedAccessKey=jvW2ph4P48/pcXWx1BJXQHJJ+qHSGcK0PMfI0fde7OY="

def run_telemetry_sample():
    # Create the client instance
    client = IoTHubDeviceClient.create_from_connection_string(CONNECTION_STRING)
    
    print("Connecting to Azure IoT Hub...")
    client.connect()
    print("Connected successfully. Sending messages every 5 seconds (Press Ctrl+C to stop)")

    counter = 1
    try:
        while True:
            # Construct the message string
            message = json.dumps({"lastMessage": "Hello " + str(counter)})
            
            # Wrap it in an Azure Message object
            msg = Message(message)
            msg.content_encoding = "utf-8"
            msg.content_type = "application/json"

            # Send the message
            print(f"Sending message: {message}")
            client.send_message(msg)
            print("Message successfully sent!")

            counter += 1
            time.sleep(5)

    except KeyboardInterrupt:
        print("\nStopping the program...")
    finally:
        # Clean up the connection
        client.disconnect()
        print("Disconnected.")

if __name__ == "__main__":
    run_telemetry_sample()