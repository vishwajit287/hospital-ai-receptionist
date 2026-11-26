import json
import logging

from openai import AsyncOpenAI

from app.config import settings
from app.agents.prompts import (
    PATIENT_AND_BOOKING_INSTRUCTIONS,
    RAG_INSTRUCTIONS,
    RECEPTIONIST_SYSTEM_PROMPT,
    TOOL_USAGE_INSTRUCTIONS,
)
from app.agents.tools import TOOLS, TOOL_REGISTRY

from app.workflows.emergency_handling import detect_emergency, get_emergency_response

logger = logging.getLogger(__name__)


class ReceptionistAgent:

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)

        # Development-only session storage.
        self.conversations: dict[str, list] = {}

    async def process_message(self, session_id: str, message: str) -> dict:

        if detect_emergency(message):
            return {
                "response": get_emergency_response(),
                "intent": "emergency",
                "requires_human": True,
            }

        history = self.conversations.get(session_id, [])

        conversation_input = history + [{"role": "user", "content": message}]

        instructions = (
            RECEPTIONIST_SYSTEM_PROMPT
            + TOOL_USAGE_INSTRUCTIONS
            + PATIENT_AND_BOOKING_INSTRUCTIONS
            + RAG_INSTRUCTIONS
        )

        try:
            response = await self.client.responses.create(
                model=settings.openai_model,
                instructions=instructions,
                input=conversation_input,
                tools=TOOLS,
                tool_choice="auto",
            )

            # Process requested backend tools.
            tool_rounds = 0

            while True:

                function_calls = [
                    item for item in response.output if item.type == "function_call"
                ]

                if not function_calls:
                    break

                tool_rounds += 1

                if tool_rounds > 5:
                    raise RuntimeError("Maximum tool execution rounds exceeded.")

                # Preserve the model's tool-call output.
                conversation_input.extend(response.output)

                for call in function_calls:

                    tool_function = TOOL_REGISTRY.get(call.name)

                    if not tool_function:
                        result = {
                            "success": False,
                            "message": "Requested tool is unavailable.",
                        }

                    else:
                        try:
                            arguments = json.loads(call.arguments)

                            result = tool_function(**arguments)

                        except (ValueError, TypeError) as exc:
                            logger.warning(
                                "Invalid tool arguments for %s: %s", call.name, exc
                            )

                            result = {
                                "success": False,
                                "message": "Invalid tool arguments.",
                            }

                    conversation_input.append(
                        {
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": json.dumps(result),
                        }
                    )

                # Send tool results back to OpenAI.
                response = await self.client.responses.create(
                    model=settings.openai_model,
                    instructions=instructions,
                    input=conversation_input,
                    tools=TOOLS,
                    tool_choice="auto",
                )

            assistant_message = response.output_text

            conversation_input.append(
                {"role": "assistant", "content": assistant_message}
            )

            self.conversations[session_id] = conversation_input

            return {
                "response": assistant_message,
                "intent": "hospital_enquiry",
                "requires_human": False,
            }

        except Exception:
            logger.exception("Receptionist processing failed")

            return {
                "response": (
                    "I'm sorry, I couldn't process your request. "
                    "Please contact the hospital reception team."
                ),
                "intent": "system_error",
                "requires_human": True,
            }


receptionist_agent = ReceptionistAgent()
