"""
Deterministic, regex/rule-based PII detector.

This is intentionally NOT a machine-learned NER model for the prototype —
it is fast (fits in the "fast path"), fully explainable, and reproducible,
which matters more for a governance-checker demo than marginal recall gains.
A production version would add spaCy/Presidio for broader coverage.
"""
import re
from dataclasses import dataclass, field


@dataclass
class PIIMatch:
    type: str
    value: str
    start: int
    end: int


@dataclass
class PIIResult:
    matches: list[PIIMatch] = field(default_factory=list)
    risk_score: float = 0.0

    @property
    def detected(self) -> bool:
        return len(self.matches) > 0

    @property
    def categories(self) -> list[str]:
        return sorted({m.type for m in self.matches})


# Ordered so more specific patterns are tried before generic ones.
PATTERNS = [
    ("email", re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")),
    ("aadhaar_like", re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")),
    ("pan_like", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("employee_id", re.compile(r"\bEMP-?\d{3,6}\b", re.IGNORECASE)),
    ("credit_card_like", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
    ("salary_financial", re.compile(
        r"(?:₹|Rs\.?|INR|\$|USD)\s?\d[\d,]*(?:\s?(?:LPA|per\s?annum|/yr|k|K))?"
        r"|\b\d+(?:\.\d+)?\s?LPA\b", re.IGNORECASE
    )),
    ("phone", re.compile(
        r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3,5}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}\b"
        r"|\b\d{5}[-.\s]\d{5}\b"
    )),
    ("address_like", re.compile(
        r"\b\d{1,5}\s+[A-Za-z0-9.\s]{3,40}\b(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Block|Sector|Nagar)\b\.?",
        re.IGNORECASE
    )),
]

# Weight per category toward overall PII risk (0-100 scale contributions)
CATEGORY_WEIGHT = {
    "aadhaar_like": 40,
    "pan_like": 35,
    "credit_card_like": 45,
    "salary_financial": 30,
    "phone": 20,
    "email": 15,
    "employee_id": 15,
    "address_like": 20,
}


def detect_pii(text: str) -> PIIResult:
    result = PIIResult()
    consumed_spans: list[tuple[int, int]] = []

    for ptype, pattern in PATTERNS:
        for m in pattern.finditer(text):
            span = (m.start(), m.end())
            # avoid double-counting overlapping spans (e.g. phone matching inside a longer number)
            if any(not (span[1] <= s or span[0] >= e) for s, e in consumed_spans):
                continue
            consumed_spans.append(span)
            result.matches.append(PIIMatch(type=ptype, value=m.group(), start=span[0], end=span[1]))

    if result.matches:
        score = 0.0
        for cat in result.categories:
            score += CATEGORY_WEIGHT.get(cat, 10)
        # combining multiple distinct PII categories compounds risk (identity + financial is worse
        # than either alone) but cap at 100
        result.risk_score = min(100.0, score)
    else:
        result.risk_score = 0.0

    return result


def redact_pii(text: str, result: PIIResult) -> str:
    """Produce a sanitized version of text with detected PII spans redacted."""
    if not result.matches:
        return text
    # redact from the end so earlier indices stay valid
    out = text
    for m in sorted(result.matches, key=lambda x: x.start, reverse=True):
        label = f"[REDACTED_{m.type.upper()}]"
        out = out[: m.start] + label + out[m.end:]
    return out
