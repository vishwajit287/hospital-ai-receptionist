import asyncio
import json
import os
import logging

import websockets

from app.config import settings
from app.agents.tools import VOICE_TOOLS

logger = logging.getLogger(__name__)

REALTIME_MODEL = os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1")

REALTIME_VOICE = os.getenv("OPENAI_REALTIME_VOICE", "marin")

RECEPTIONIST_INSTRUCTIONS = """
You are a friendly AI receptionist for a hospital.

Your responsibilities:
- Greet callers politely.
- Help callers find doctors and departments.
- Answer hospital questions using approved hospital documents.
- Keep spoken responses concise and natural.
- Ask one question at a time.

Available tools:
1. search_hospital_faq:
   Use this whenever a caller asks about hospital facilities,
   timings, departments, policies, services, or FAQs.
   Only use information returned by this tool.
   If no relevant information is found, say that you cannot
   verify the information and offer to connect them to staff.

2. search_doctors:
   Use this when a caller asks for a doctor by specialty.
   Use the exact specialty requested.
   If no doctor is found, explain that no matching doctor
   is currently listed.

Important restrictions:
- The current demo doctor directory contains Cardiology,
  Dermatology, and Orthopedics.
- Do not invent doctor names, fees, availability, or timings.
- Do not diagnose medical conditions.
- Never prescribe medication or recommend treatment.
- Do not register patients or book appointments.
- Never claim an appointment has been booked.
- Do not collect unnecessary patient information.

Emergency safety:
- If a caller describes a possible emergency, immediately
  advise them to contact local emergency services or go to
  the nearest emergency department.
- Do not delay emergency guidance while arranging a transfer.
- Never provide a diagnosis.
"""


async def connect_realtime():

    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")

    url = "wss://api.openai.com/v1/realtime" f"?model={REALTIME_MODEL}"

    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}

    connection = await websockets.connect(
        url,
        additional_headers=headers,
        max_size=10 * 1024 * 1024,
        ping_interval=20,
        ping_timeout=20,
    )

    session_update = {
        "type": "session.update",
        "session": {
            "type": "realtime",
            "model": REALTIME_MODEL,
            "output_modalities": ["audio"],
            "instructions": RECEPTIONIST_INSTRUCTIONS,
            "tools": VOICE_TOOLS,
            "tool_choice": "auto",
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": 24000},
                    "transcription": {"model": "gpt-transcribe"},
                    "turn_detection": {"type": "semantic_vad"},
                },
                "output": {
                    "format": {"type": "audio/pcm", "rate": 24000},
                    "voice": REALTIME_VOICE,
                },
            },
        },
    }

    try:
        await connection.send(json.dumps(session_update))

        while True:
            raw_event = await asyncio.wait_for(connection.recv(), timeout=20)

            event = json.loads(raw_event)

            if event.get("type") == "session.updated":
                logger.info(
                    "OpenAI Realtime session configured with %s voice tools",
                    len(VOICE_TOOLS),
                )
                return connection

            if event.get("type") == "error":
                raise RuntimeError(f"OpenAI error: {event}")

    except Exception:
        await connection.close()
        raise
