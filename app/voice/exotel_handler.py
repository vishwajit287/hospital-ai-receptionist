
import asyncio
import base64
import json
import logging

from fastapi import WebSocket, WebSocketDisconnect

from app.voice.realtime_client import connect_realtime
from app.agents.tools import TOOL_REGISTRY, VOICE_TOOL_NAMES

from app.workflows.emergency_handling import (
    detect_emergency,
    get_emergency_response
)

logger = logging.getLogger(__name__)

EXOTEL_PACKET_SIZE = 3200
EXOTEL_SAMPLE_RATE = "24000"


async def execute_voice_tool(name: str, arguments_json: str) -> dict:
    """
    Execute only explicitly permitted read-only voice tools.
    """

    if name not in VOICE_TOOL_NAMES:
        return {
            "success": False,
            "message": "This operation is not available through the voice assistant."
        }

    try:
        arguments = json.loads(arguments_json)

        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a JSON object.")

        if name == "search_hospital_faq":
            question = arguments.get("question")

            if not isinstance(question, str) or not question.strip():
                raise ValueError("A valid question is required.")

            if len(question) > 1000:
                raise ValueError("Question is too long.")

        elif name == "search_doctors":
            specialty = arguments.get("specialty")

            if not isinstance(specialty, str) or not specialty.strip():
                raise ValueError("A valid specialty is required.")

            if len(specialty) > 100:
                raise ValueError("Specialty is too long.")

        function = TOOL_REGISTRY[name]

        result = await asyncio.to_thread(
            function,
            **arguments
        )

        return {
            "success": True,
            "result": result
        }

    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        logger.warning("Invalid voice tool arguments: %s", exc)

        return {
            "success": False,
            "message": "The request could not be processed. Please try again."
        }

    except Exception:
        logger.exception("Voice tool execution failed: %s", name)

        return {
            "success": False,
            "message": "The hospital information service is temporarily unavailable."
        }


async def handle_exotel_connection(websocket: WebSocket):

    await websocket.accept()

    realtime = None
    stream_sid = None
    call_started = False

    output_buffer = bytearray()
    audio_generated = False
    
    emergency_triggered = False
    emergency_guidance_pending = False
    response_in_progress = False

    try:
        logger.info("Exotel WebSocket connected")

        realtime = await connect_realtime()

        logger.info("OpenAI Realtime connected")

        async def send_exotel_event(event):
            await websocket.send_text(json.dumps(event))

        async def receive_from_exotel():

            nonlocal stream_sid, call_started

            while True:

                raw_message = await websocket.receive_text()
                event = json.loads(raw_message)

                event_type = event.get("event")

                if event_type == "connected":
                    logger.info("Exotel connected event received")

                elif event_type == "start":

                    start_data = event.get("start", {})

                    stream_sid = (
                        start_data.get("stream_sid")
                        or event.get("stream_sid")
                    )

                    media_format = start_data.get(
                        "media_format", {}
                    )

                    sample_rate = str(
                        media_format.get("sample_rate", "")
                    )

                    logger.info(
                        "Call started | SID=%s | Format=%s",
                        stream_sid,
                        media_format
                    )

                    if not stream_sid:
                        raise RuntimeError("Exotel stream_sid missing")

                    if sample_rate != EXOTEL_SAMPLE_RATE:
                        raise RuntimeError(
                            f"Expected {EXOTEL_SAMPLE_RATE} Hz audio, "
                            f"received {sample_rate} Hz"
                        )

                    call_started = True

                    await realtime.send(json.dumps({
                        "type": "response.create",
                        "response": {
                            "output_modalities": ["audio"],
                            "instructions": (
                                "Greet the caller as the hospital's "
                                "AI receptionist. Introduce yourself "
                                "and ask how you can help."
                            )
                        }
                    }))

                elif event_type == "media":

                    if not call_started:
                        continue

                    payload = event.get(
                        "media", {}
                    ).get("payload")

                    if payload:
                        await realtime.send(json.dumps({
                            "type": "input_audio_buffer.append",
                            "audio": payload
                        }))

                elif event_type == "dtmf":

                    digit = event.get(
                        "dtmf", {}
                    ).get("digit")

                    logger.info("DTMF received: %s", digit)

                elif event_type == "mark":

                    logger.info(
                        "Exotel playback completed: %s",
                        event.get("mark", {}).get("name")
                    )

                elif event_type == "stop":

                    logger.info("Exotel call stopped")
                    break

        async def receive_from_openai():

            nonlocal output_buffer, audio_generated
            nonlocal emergency_triggered
            nonlocal emergency_guidance_pending
            nonlocal response_in_progress

            async for raw_event in realtime:

                event = json.loads(raw_event)
                event_type = event.get("type")

                if event_type == "response.created":
                    audio_generated = False
                    response_in_progress = True
                    
                    # If an earlier response was cancelled for an emergency,
                    # now deliver the emergency guidance.
                    if emergency_guidance_pending:
                        emergency_guidance_pending = False

                        await realtime.send(json.dumps({
                            "type": "response.create",
                            "response": {
                                "output_modalities": ["audio"],
                                "instructions": (
                                    "Speak the following emergency guidance clearly "
                                    "and immediately. Do not add diagnosis or medical "
                                    "advice. Message: "
                                    + get_emergency_response()
                                )
                            }
                        }))
                        continue

                    if response.get("status") != "completed":
                        logger.warning(
                            "Realtime response status: %s",
                            response.get("status")
                        )
                        continue

                elif event_type == "response.output_audio.delta":

                    audio_generated = True

                    audio_bytes = base64.b64decode(
                        event["delta"]
                    )

                    output_buffer.extend(audio_bytes)

                    while len(output_buffer) >= EXOTEL_PACKET_SIZE:

                        packet = bytes(
                            output_buffer[:EXOTEL_PACKET_SIZE]
                        )

                        del output_buffer[:EXOTEL_PACKET_SIZE]

                        await send_exotel_event({
                            "event": "media",
                            "stream_sid": stream_sid,
                            "media": {
                                "payload": base64.b64encode(
                                    packet
                                ).decode("ascii")
                            }
                        })

                elif event_type == "response.output_audio.done":

                    if output_buffer:

                        remainder = len(output_buffer) % 320

                        if remainder:
                            output_buffer.extend(
                                b"\x00" * (320 - remainder)
                            )

                        packet = bytes(output_buffer)
                        output_buffer.clear()

                        await send_exotel_event({
                            "event": "media",
                            "stream_sid": stream_sid,
                            "media": {
                                "payload": base64.b64encode(
                                    packet
                                ).decode("ascii")
                            }
                        })

                elif event_type == "input_audio_buffer.speech_started":

                    logger.info("Caller interruption detected")

                    if stream_sid:
                        await send_exotel_event({
                            "event": "clear",
                            "stream_sid": stream_sid
                        })

                elif event_type == "response.done":

                    response = event.get("response", {})

                    if response.get("status") != "completed":
                        logger.warning(
                            "Realtime response status: %s",
                            response.get("status")
                        )
                        continue

                    function_calls = [
                        item
                        for item in response.get("output", [])
                        if item.get("type") == "function_call"
                    ]

                    # Execute every function call in this response.
                    for call in function_calls:

                        name = call.get("name", "")
                        call_id = call.get("call_id")
                        arguments = call.get("arguments", "{}")

                        if not call_id:
                            logger.error(
                                "Function call missing call_id: %s",
                                name
                            )
                            continue

                        logger.info(
                            "Executing voice tool: %s",
                            name
                        )

                        result = await execute_voice_tool(
                            name,
                            arguments
                        )

                        await realtime.send(json.dumps({
                            "type": "conversation.item.create",
                            "item": {
                                "type": "function_call_output",
                                "call_id": call_id,
                                "output": json.dumps(
                                    result,
                                    ensure_ascii=False,
                                    default=str
                                )
                            }
                        }))

                    if function_calls:
                        # Ask Realtime to speak using the tool results.
                        await realtime.send(json.dumps({
                            "type": "response.create",
                            "response": {
                                "output_modalities": ["audio"]
                            }
                        }))

                    elif audio_generated and stream_sid:
                        await send_exotel_event({
                            "event": "mark",
                            "stream_sid": stream_sid,
                            "mark": {
                                "name": "ai-response-completed"
                            }
                        })

                elif event_type == "error":

                    logger.error(
                        "OpenAI Realtime error: %s",
                        event
                    )
                    
                elif event_type == "conversation.item.input_audio_transcription.completed":

                    transcript = event.get("transcript", "").strip()

                    if transcript:
                        # Do not log the caller's actual words or medical details.
                        logger.info(
                            "Caller transcription received | Characters=%d",
                            len(transcript)
                        )

                        if not emergency_triggered and detect_emergency(transcript):

                            emergency_triggered = True
                            emergency_guidance_pending = True

                            logger.warning(
                                "Possible emergency detected during call"
                            )

                            # Clear audio already queued at Exotel.
                            if stream_sid:
                                await send_exotel_event({
                                    "event": "clear",
                                    "stream_sid": stream_sid
                                })

                            if response_in_progress:
                                # Cancel the current AI response.
                                await realtime.send(json.dumps({
                                    "type": "response.cancel"
                                }))
                            else:
                                # No active response: deliver emergency guidance now.
                                emergency_guidance_pending = False

                                await realtime.send(json.dumps({
                                    "type": "response.create",
                                    "response": {
                                        "output_modalities": ["audio"],
                                        "instructions": (
                                            "Speak the following emergency guidance "
                                            "clearly and immediately. Do not add "
                                            "diagnosis or medical advice. Message: "
                                            + get_emergency_response()
                                        )
                                    }
                                }))

        tasks = [
            asyncio.create_task(receive_from_exotel()),
            asyncio.create_task(receive_from_openai())
        ]

        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()

        await asyncio.gather(
            *pending,
            return_exceptions=True
        )

        for task in done:
            exception = task.exception()

            if exception:
                raise exception

    except WebSocketDisconnect:
        logger.info("Exotel caller disconnected")

    except Exception:
        logger.exception("Voice bridge failed")

    finally:

        if realtime:
            await realtime.close()

        logger.info("Voice bridge closed")
