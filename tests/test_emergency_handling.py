
from app.workflows.emergency_handling import detect_emergency


def test_emergency_phrases():
    emergency_messages = [
        "I am having severe chest pain.",
        "I cannot breathe properly.",
        "My father is unconscious.",
        "Someone is not responding.",
        "I think I am having a heart attack.",
        "My mother is showing stroke symptoms.",
        "I am struggling to breathe.",
        "The bleeding will not stop.",
        "I am having a seizure.",
    ]

    for message in emergency_messages:
        assert detect_emergency(message), message


def test_explicit_negation():
    normal_messages = [
        "I do not have chest pain.",
        "I am not having chest pain.",
        "There is no chest pain.",
        "I don't have difficulty breathing.",
    ]

    for message in normal_messages:
        assert not detect_emergency(message), message


def test_empty_and_normal_messages():
    assert not detect_emergency("")
    assert not detect_emergency("I need to book an appointment.")
    assert not detect_emergency("What are your hospital timings?")


def test_not_breathing_is_an_emergency():
    assert detect_emergency("The patient is not breathing.")
    assert detect_emergency("He is not responding.")


if __name__ == "__main__":
    test_emergency_phrases()
    test_explicit_negation()
    test_empty_and_normal_messages()
    test_not_breathing_is_an_emergency()

    print("All emergency detection tests passed.")
