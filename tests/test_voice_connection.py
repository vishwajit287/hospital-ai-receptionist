
import os
import websocket

from dotenv import load_dotenv

load_dotenv()

NGROK_URL = os.getenv("NGROK_URL")
SECRET = os.getenv("VOICE_WS_SECRET")

url = (
    f"{NGROK_URL.replace('https://', 'wss://')}"
    f"/api/v1/voice/exotel/{SECRET}"
    "?sample_rate=24000"
)

ws = websocket.create_connection(url, timeout=10)

print("WebSocket connection successful!")

ws.close()
