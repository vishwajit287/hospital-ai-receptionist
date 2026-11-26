import hmac
import logging
import os

from fastapi import APIRouter, WebSocket, Query
from fastapi.responses import Response

from app.voice.exotel_handler import handle_exotel_connection
from app.database.database import SessionLocal
from app.database.models import CallHandoff

router = APIRouter(prefix="/api/v1/voice", tags=["Voice"])

logger = logging.getLogger(__name__)


@router.websocket("/exotel/{secret}")
async def exotel_voice_websocket(websocket: WebSocket, secret: str):
    expected_secret = os.getenv("VOICE_WS_SECRET", "")

    if not expected_secret or not hmac.compare_digest(
        secret, expected_secret
    ):
        await websocket.close(code=1008)
        return

    await handle_exotel_connection(websocket)


@router.get("/exotel/passthru/{secret}")
def exotel_passthru(
    secret: str,
    call_sid: str | None = Query(default=None, alias="CallSid")
):
    expected_secret = os.getenv("EXOTEL_PASSTHRU_SECRET", "")

    if not expected_secret or not hmac.compare_digest(
        secret, expected_secret
    ):
        return Response(status_code=403)

    # Fail-safe: route to reception if the call identifier is missing.
    if not call_sid:
        logger.error("Exotel Passthru received no CallSid")
        return Response(status_code=200)

    db = SessionLocal()

    try:
        handoff = db.get(CallHandoff, call_sid)

        if handoff and handoff.status in ("pending", "routing"):
            handoff.status = "routing"
            db.commit()

            logger.info("Emergency handoff approved for call")

            return Response(status_code=200)

        # No pending emergency handoff: normal call completion.
        return Response(status_code=302)

    except Exception:
        db.rollback()

        # Fail-safe: send the call to reception if the database
        # cannot establish whether an emergency handoff is pending.
        logger.exception("Passthru decision failed; using reception fallback")
        return Response(status_code=200)

    finally:
        db.close()