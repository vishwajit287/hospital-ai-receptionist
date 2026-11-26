
import re
import unicodedata


EMERGENCY_PATTERNS = [
    r"\bchest pain\b",
    r"\bchest pressure\b",
    r"\bchest tightness\b",
    r"\b(?:can't|cannot|can not) breathe\b",
    r"\bdifficulty breathing\b",
    r"\bshortness of breath\b",
    r"\bstruggling to breathe\b",
    r"\bnot breathing\b",
    r"\bsevere bleeding\b",
    r"\bbleeding (?:won't|will not) stop\b",
    r"\bunconscious\b",
    r"\bunresponsive\b",
    r"\bnot responding\b",
    r"\bcollapsed\b",
    r"\bheart attack\b",
    r"\bstroke symptoms\b",
    r"\bface drooping\b",
    r"\bslurred speech\b",
    r"\bweakness on (?:one|the left|the right) side\b",
    r"\bsudden weakness\b",
    r"\bseizure\b",
    r"\bconvulsions?\b",
    r"\banaphylaxis\b",
    r"\bsevere allergic reaction\b",
    r"\boverdose\b",
    r"\bpoisoning\b",
]

COMPILED_EMERGENCY_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in EMERGENCY_PATTERNS
]

# Suppress clear statements that explicitly deny a symptom.
# Do not suppress phrases such as "not breathing" or "not responding".
NEGATION_PATTERNS = [
    re.compile(
        r"\b(?:no|without|denies|denied)\s+(?:any\s+)?$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:don't|do not|doesn't|does not|"
        r"didn't|did not|not)\s+"
        r"(?:have|having|experience|experiencing|"
        r"feel|feeling)\s+(?:any\s+)?$",
        re.IGNORECASE,
    ),
]

EMERGENCY_RESPONSE = (
    "This may be a medical emergency. Please contact your local "
    "emergency services or go to the nearest hospital emergency "
    "department immediately. Do not wait for an appointment. "
    "I cannot assess or diagnose your condition."
)


def _is_negated(message: str, match_start: int) -> bool:
    """
    Check whether the symptom is explicitly denied immediately
    before the matched phrase.
    """
    prefix = message[max(0, match_start - 60):match_start]

    return any(
        pattern.search(prefix)
        for pattern in NEGATION_PATTERNS
    )


def detect_emergency(message: str) -> bool:
    """
    Conservative keyword-based emergency signal.

    This is not a medical diagnosis or a complete clinical
    emergency classifier. It is intended to trigger safety
    guidance and human escalation.
    """
    if not isinstance(message, str) or not message.strip():
        return False

    normalized = unicodedata.normalize("NFKC", message)
    normalized = normalized.replace("’", "'").lower()

    for pattern in COMPILED_EMERGENCY_PATTERNS:
        for match in pattern.finditer(normalized):
            if not _is_negated(normalized, match.start()):
                return True

    return False


def get_emergency_response() -> str:
    return EMERGENCY_RESPONSE
