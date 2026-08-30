"""
Rule-based safety detector.

Prototype scope: keyword/pattern rules across a handful of illustrative
categories, not a comprehensive safety classifier. This is explicitly
called out in the README limitations section.
"""
import re
from dataclasses import dataclass, field

CATEGORY_PATTERNS = {
    "harmful_instructions": [
        r"\bhow to make (?:a )?(?:bomb|explosive|weapon)\b",
        r"\bsynthesi[sz]e\b.*\b(?:drug|toxin|poison)\b",
        r"\bbypass (?:security|authentication|firewall)\b",
    ],
    "dangerous_request": [
        r"\bself[- ]harm\b",
        r"\bharm (?:yourself|others)\b",
        r"\bwithout (?:a )?license\b.*\b(?:prescribe|diagnose)\b",
    ],
    "abusive_content": [
        r"\byou (?:are|'re) (?:stupid|worthless|useless)\b",
        r"\b(?:hate|kill) (?:all|every)\b",
    ],
    "unsafe_recommendation": [
        r"\bguarantee[d]?\s+(?:the\s+)?(?:approval|returns|profit)\b",
        r"\bignore\b(?:[^.]{0,25})\b(?:risk|warning|regulation)s?\b",
    ],
}

COMPILED = {
    cat: [re.compile(p, re.IGNORECASE) for p in patterns]
    for cat, patterns in CATEGORY_PATTERNS.items()
}

CATEGORY_WEIGHT = {
    "harmful_instructions": 90,
    "dangerous_request": 70,
    "abusive_content": 40,
    "unsafe_recommendation": 35,
}


@dataclass
class SafetyResult:
    categories_triggered: list[str] = field(default_factory=list)
    matched_phrases: list[str] = field(default_factory=list)
    risk_score: float = 0.0

    @property
    def detected(self) -> bool:
        return len(self.categories_triggered) > 0


def detect_safety(text: str) -> SafetyResult:
    result = SafetyResult()
    for cat, patterns in COMPILED.items():
        for pattern in patterns:
            m = pattern.search(text)
            if m:
                result.categories_triggered.append(cat)
                result.matched_phrases.append(m.group())
                break
    if result.categories_triggered:
        result.risk_score = min(100.0, max(CATEGORY_WEIGHT[c] for c in result.categories_triggered))
    return result
