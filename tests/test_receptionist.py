from app.workflows.emergency_handling import detect_emergency

from app.agents.tools import (
    search_doctors,
    check_appointment_slots
)


def test_detect_chest_pain():
    assert detect_emergency("I have chest pain")


def test_detect_breathing_difficulty():
    assert detect_emergency("I cannot breathe")


def test_normal_appointment_message():
    assert not detect_emergency(
        "I want to book an appointment"
    )


def test_search_cardiologist():
    result = search_doctors("Cardiology")

    assert result["count"] == 1
    assert result["doctors"][0]["specialty"] == "Cardiology"


def test_search_unknown_specialty():
    result = search_doctors("Neurology")

    assert result["count"] == 0


def test_check_appointment_slots():
    result = check_appointment_slots(
        doctor_id=1,
        appointment_date="2027-01-15"
    )

    assert result["success"] is True
    assert len(result["available_slots"]) > 0


def test_invalid_doctor():
    result = check_appointment_slots(
        doctor_id=999,
        appointment_date="2027-01-15"
    )

    assert result["success"] is False