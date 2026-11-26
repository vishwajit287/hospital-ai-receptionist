
import os
import websocket

from dotenv import load_dotenv

load_dotenv()

ngrok_url = os.getenv("NGROK_URL", "").rstrip("/")
secret = os.getenv("VOICE_WS_SECRET", "")

if not ngrok_url or not secret:
    raise ValueError("NGROK_URL or VOICE_WS_SECRET is missing")

ws_url = (
    ngrok_url.replace("https://", "wss://")
    + f"/api/v1/voice/exotel/{secret}"
    + "?sample_rate=24000"
)

print("Connecting to:", ngrok_url)

connection = websocket.create_connection(
    ws_url,
    timeout=10
)

print("SUCCESS: Public WebSocket connection established!")

connection.close()
