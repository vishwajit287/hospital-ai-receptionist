
import json
import websocket

from app.config import settings


def test_realtime_connection():
    model = "gpt-realtime-2.1"

    url = f"wss://api.openai.com/v1/realtime?model={model}"

    headers = [
        f"Authorization: Bearer {settings.openai_api_key}"
    ]

    connection = None

    try:
        print("Connecting to OpenAI Realtime...")

        connection = websocket.create_connection(
            url,
            header=headers,
            timeout=20
        )

        print("WebSocket connected. Waiting for session...")

        while True:
            raw_message = connection.recv()
            event = json.loads(raw_message)

            event_type = event.get("type")

            if event_type == "session.created":
                print("\nSUCCESS: OpenAI Realtime session created!")
                print("Session ID:", event["session"]["id"])
                break

            if event_type == "error":
                raise RuntimeError(
                    json.dumps(event.get("error", event), indent=2)
                )

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_realtime_connection()
