from datetime import datetime, date
from sqlalchemy import Text

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint
)

from app.database.database import Base


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(150), nullable=False)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    email = Column(String(150), nullable=True)

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)

    patient_id = Column(
        Integer,
        ForeignKey("patients.id"),
        nullable=False
    )

    doctor_id = Column(Integer, nullable=False)

    appointment_date = Column(Date, nullable=False)
    slot = Column(String(30), nullable=False)

    status = Column(
        String(30),
        default="booked",
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "doctor_id",
            "appointment_date",
            "slot",
            name="uq_doctor_appointment_slot"
        ),
    )
    
class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = Column(Integer, primary_key=True, index=True)

    content = Column(Text, nullable=False)

    source = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False)

    chunk_index = Column(Integer, nullable=False)

    embedding = Column(Vector(1536), nullable=False)
    

class CallHandoff(Base):
    __tablename__ = "call_handoffs"

    call_sid = Column(String(100), primary_key=True, index=True)

    stream_sid = Column(String(100), nullable=True)

    status = Column(
        String(30),
        default="pending",
        nullable=False
    )

    reason_code = Column(
        String(50),
        default="possible_emergency",
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )