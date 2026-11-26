from sqlalchemy.exc import SQLAlchemyError

from app.database.database import SessionLocal
from app.database.models import CallHandoff


def request_handoff(
    call_sid: str,
    stream_sid: str | None = None
) -> dict:
    """
    Persist a possible-emergency handoff request.

    Idempotent: repeated requests for the same call
    do not create duplicate records.
    """

    if not call_sid or len(call_sid) > 100:
        raise ValueError("A valid Exotel CallSid is required.")

    if stream_sid and len(stream_sid) > 100:
        raise ValueError("Invalid StreamSid.")

    db = SessionLocal()

    try:
        handoff = db.get(CallHandoff, call_sid)

        if handoff is None:
            handoff = CallHandoff(
                call_sid=call_sid,
                stream_sid=stream_sid,
                status="pending",
                reason_code="possible_emergency"
            )

            db.add(handoff)

        elif handoff.status not in ("completed", "failed"):
            handoff.status = "pending"

            if stream_sid:
                handoff.stream_sid = stream_sid

        db.commit()

        return {
            "success": True,
            "call_sid": call_sid,
            "status": handoff.status
        }

    except SQLAlchemyError:
        db.rollback()
        raise

    finally:
        db.close()


def get_handoff_status(call_sid: str) -> str | None:
    db = SessionLocal()

    try:
        handoff = db.get(CallHandoff, call_sid)

        return handoff.status if handoff else None

    finally:
        db.close()


def update_handoff_status(
    call_sid: str,
    status: str
) -> bool:

    allowed_statuses = {
        "pending",
        "transferring",
        "completed",
        "failed"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid handoff status.")

    db = SessionLocal()

    try:
        handoff = db.get(CallHandoff, call_sid)

        if not handoff:
            return False

        handoff.status = status
        db.commit()

        return True

    except SQLAlchemyError:
        db.rollback()
        raise

    finally:
        db.close()