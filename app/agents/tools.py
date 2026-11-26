from datetime import date

from sqlalchemy.exc import IntegrityError

from app.rag.retriever import search_hospital_knowledge

from app.database.database import SessionLocal
from app.database.models import Patient, Appointment

DOCTORS = [
    {
        "id": 1,
        "name": "Dr. Amit Sharma",
        "specialty": "Cardiology",
        "consultation_fee": 800,
    },
    {
        "id": 2,
        "name": "Dr. Priya Patel",
        "specialty": "Dermatology",
        "consultation_fee": 600,
    },
    {
        "id": 3,
        "name": "Dr. Rahul Mehta",
        "specialty": "Orthopedics",
        "consultation_fee": 700,
    },
]

DEMO_SLOTS = ["10:00 AM", "11:30 AM", "03:00 PM", "04:30 PM"]

def search_doctors(specialty: str) -> dict:
    matching_doctors = [
        doctor for doctor in DOCTORS if doctor["specialty"].lower() == specialty.lower()
    ]

    return {
        "specialty": specialty,
        "doctors": matching_doctors,
        "count": len(matching_doctors),
    }


def register_patient(full_name: str, phone: str, email: str) -> dict:
    """Register a patient or find an existing patient by phone."""

    full_name = full_name.strip()
    phone = phone.strip()
    email = email.strip() or None

    if not full_name or not phone:
        return {"success": False, "message": "Patient name and phone are required."}

    if len(phone) > 20:
        return {"success": False, "message": "Invalid phone number."}

    with SessionLocal() as db:
        existing_patient = db.query(Patient).filter(Patient.phone == phone).first()

        if existing_patient:
            return {
                "success": True,
                "patient_id": existing_patient.id,
                "message": "Existing patient found.",
            }

        patient = Patient(full_name=full_name, phone=phone, email=email)

        try:
            db.add(patient)
            db.commit()
            db.refresh(patient)

            return {
                "success": True,
                "patient_id": patient.id,
                "message": "Patient registered successfully.",
            }

        except IntegrityError:
            db.rollback()

            # Handle a simultaneous registration with the same phone.
            existing_patient = db.query(Patient).filter(Patient.phone == phone).first()

            if existing_patient:
                return {
                    "success": True,
                    "patient_id": existing_patient.id,
                    "message": "Existing patient found.",
                }

            return {"success": False, "message": "Patient registration failed."}


def check_appointment_slots(doctor_id: int, appointment_date: str) -> dict:
    """Return currently unbooked demo slots."""

    doctor = next((d for d in DOCTORS if d["id"] == doctor_id), None)

    if not doctor:
        return {"success": False, "message": "Doctor not found."}

    try:
        requested_date = date.fromisoformat(appointment_date)
    except ValueError:
        return {"success": False, "message": "Invalid date. Use YYYY-MM-DD."}

    if requested_date < date.today():
        return {"success": False, "message": "Appointment date cannot be in the past."}

    with SessionLocal() as db:
        booked_slots = (
            db.query(Appointment.slot)
            .filter(
                Appointment.doctor_id == doctor_id,
                Appointment.appointment_date == requested_date,
                Appointment.status == "booked",
            )
            .all()
        )

        booked_slot_names = {row[0] for row in booked_slots}

        available_slots = [slot for slot in DEMO_SLOTS if slot not in booked_slot_names]

    return {
        "success": True,
        "doctor": doctor["name"],
        "date": appointment_date,
        "available_slots": available_slots,
    }


def book_appointment(
    patient_id: int,
    doctor_id: int,
    appointment_date: str,
    slot: str,
    patient_confirmed: bool,
) -> dict:
    """Book an appointment after explicit patient confirmation."""

    if patient_confirmed is not True:
        return {"success": False, "message": "Patient confirmation is required."}

    doctor = next((d for d in DOCTORS if d["id"] == doctor_id), None)

    if not doctor:
        return {"success": False, "message": "Doctor not found."}

    if slot not in DEMO_SLOTS:
        return {"success": False, "message": "Invalid appointment slot."}

    try:
        requested_date = date.fromisoformat(appointment_date)
    except ValueError:
        return {"success": False, "message": "Invalid date format."}

    if requested_date < date.today():
        return {"success": False, "message": "Appointment date cannot be in the past."}

    with SessionLocal() as db:

        patient = db.query(Patient).filter(Patient.id == patient_id).first()

        if not patient:
            return {"success": False, "message": "Patient registration not found."}

        existing_appointment = (
            db.query(Appointment)
            .filter(
                Appointment.doctor_id == doctor_id,
                Appointment.appointment_date == requested_date,
                Appointment.slot == slot,
                Appointment.status == "booked",
            )
            .first()
        )

        if existing_appointment:
            return {
                "success": False,
                "message": "This appointment slot is no longer available.",
            }

        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            appointment_date=requested_date,
            slot=slot,
            status="booked",
        )

        try:
            db.add(appointment)
            db.commit()
            db.refresh(appointment)

            return {
                "success": True,
                "appointment_id": appointment.id,
                "booking_reference": f"APT-{appointment.id:06d}",
                "patient_name": patient.full_name,
                "doctor": doctor["name"],
                "appointment_date": appointment_date,
                "slot": slot,
                "message": "Appointment booked successfully.",
            }

        except IntegrityError:
            db.rollback()

            return {"success": False, "message": "This slot has already been booked."}


def search_hospital_faq(question: str) -> dict:

    results = search_hospital_knowledge(question=question, top_k=5)

    if not results:
        return {
            "found": False,
            "message": ("No sufficiently relevant hospital " "information was found."),
        }

    return {"found": True, "results": results}


TOOLS = [
    {
        "type": "function",
        "name": "search_doctors",
        "description": "Find hospital doctors by specialty.",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"specialty": {"type": "string"}},
            "required": ["specialty"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "check_appointment_slots",
        "description": "Check available slots for a doctor on a date.",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "doctor_id": {"type": "integer"},
                "appointment_date": {"type": "string"},
            },
            "required": ["doctor_id", "appointment_date"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "register_patient",
        "description": (
            "Register a patient after collecting their name and phone. "
            "Use an empty email string if they do not provide an email."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "full_name": {"type": "string"},
                "phone": {"type": "string"},
                "email": {"type": "string"},
            },
            "required": ["full_name", "phone", "email"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "book_appointment",
        "description": (
            "Create an appointment only after the patient has explicitly "
            "confirmed the doctor, date and slot. A registered patient "
            "and currently available slot are required."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "integer"},
                "doctor_id": {"type": "integer"},
                "appointment_date": {"type": "string"},
                "slot": {"type": "string"},
                "patient_confirmed": {"type": "boolean"},
            },
            "required": [
                "patient_id",
                "doctor_id",
                "appointment_date",
                "slot",
                "patient_confirmed",
            ],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "search_hospital_faq",
        "description": (
            "Search approved hospital documents for information about "
            "hospital facilities, departments, contact details, policies "
            "and frequently asked questions."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
            "additionalProperties": False,
        },
    },
]

VOICE_TOOL_NAMES = {
    "search_doctors",
    "search_hospital_faq",
}

VOICE_TOOLS = [
    tool
    for tool in TOOLS
    if tool["name"] in VOICE_TOOL_NAMES
]

TOOL_REGISTRY = {
    "search_doctors": search_doctors,
    "check_appointment_slots": check_appointment_slots,
    "register_patient": register_patient,
    "book_appointment": book_appointment,
    "search_hospital_faq": search_hospital_faq,
}
