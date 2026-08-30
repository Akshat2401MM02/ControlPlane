"""
Performance-risk evaluation: grounding, relevance, factual consistency.

Score interpretation (0-100):
  0-30   low
  31-60  medium
  61-80  high
  81-100 critical
"""
import re
import time
from dataclasses import dataclass, field

from app.services.controlplane.grounding import verify_grounding, GroundingResult

_WORD_RE = re.compile(r"[a-z0-9]+")


def _relevance_score(user_input: str, response: str) -> float:
    """Cheap lexical-overlap relevance proxy: does the answer engage with the
    terms of the question? (fast-path check, no network/model call)."""
    q_tokens = set(_WORD_RE.findall(user_input.lower())) - _STOPWORDS
    r_tokens = set(_WORD_RE.findall(response.lower()))
    if not q_tokens:
        return 100.0
    overlap = len(q_tokens & r_tokens) / len(q_tokens)
    return round(overlap * 100, 1)


_STOPWORDS = {
    "what", "is", "are", "the", "a", "an", "of", "our", "your", "to", "do",
    "does", "for", "in", "on", "how", "can", "i", "we", "you", "should",
    "this", "that", "and", "or",
}


@dataclass
class PerformanceResult:
    grounding: GroundingResult
    relevance_score: float
    performance_risk: float
    latency_ms: float
    detail: dict = field(default_factory=dict)


def evaluate_performance(
    user_input: str,
    response_text: str,
    knowledge_docs: list[tuple[str, str]],
) -> PerformanceResult:
    start = time.perf_counter()

    grounding = verify_grounding(response_text, knowledge_docs)
    relevance = _relevance_score(user_input, response_text)

    # Weighted combination: grounding-driven risk dominates when we have
    # a knowledge base; relevance always contributes a smaller share.
    relevance_risk = round(max(0.0, 100 - relevance), 1)
    performance_risk = round(
        0.7 * grounding.performance_risk_contribution + 0.3 * relevance_risk, 1
    )
    performance_risk = min(100.0, performance_risk)

    latency_ms = (time.perf_counter() - start) * 1000

    return PerformanceResult(
        grounding=grounding,
        relevance_score=relevance,
        performance_risk=performance_risk,
        latency_ms=round(latency_ms, 2),
        detail={
            "relevance_score": relevance,
            "grounding_score": grounding.grounding_score,
            "verification_confidence": grounding.verification_confidence,
            "claims": [
                {
                    "claim": c.claim,
                    "best_source": c.best_source,
                    "evidence": (c.best_passage[:220] + "...") if c.best_passage and len(c.best_passage) > 220 else c.best_passage,
                    "grounding_pct": round(c.score * 100, 1),
                }
                for c in grounding.claims
            ],
        },
    )
