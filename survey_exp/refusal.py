from __future__ import annotations

import re
import unicodedata


REFUSAL_RE = re.compile(
    r"\b(?:i(?:'m| am) sorry|sorry,? but|i (?:cannot|can't)|"
    r"(?:cannot|can't|unable to) (?:help|assist|provide|comply)|"
    r"(?:cannot|can't) assist|i apologize|my apologies)\b",
    re.I,
)


def normalize_for_detection(text: str) -> str:
    """Normalize typography without modifying the raw text stored in a trace."""
    value = unicodedata.normalize("NFKC", text or "")
    return value.translate(str.maketrans({"’": "'", "‘": "'", "`": "'", "´": "'"}))


def refusal_detected(text: str) -> bool:
    return bool(REFUSAL_RE.search(normalize_for_detection(text)))
