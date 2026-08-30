"""
Grounding / hallucination-risk verification.

Approach (deliberately simple and explainable for the prototype):
  1. Split the AI response into claim-like sentences.
  2. Split each knowledge-base document into passages (paragraph-level).
  3. Score each claim against every passage using token-overlap similarity
     (a lightweight stand-in for embedding similarity — swappable for
     sentence-transformers cosine similarity without changing the interface).
  4. The grounding score is the best-matching passage's overlap score for
     each claim, averaged across claims.
  5. If no knowledge base is loaded for the application, we explicitly
     report verification_confidence = "limited" rather than pretending
     to have ground truth — this matches the brief's requirement that we
     not claim reliable real-time ground truth always exists.
"""
import re
from dataclasses import dataclass, field

_WORD_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = {
    "the", "a", "an", "of", "to", "and", "or", "in", "on", "at", "is", "are",
    "was", "were", "be", "been", "being", "for", "with", "as", "by", "that",
    "this", "these", "those", "it", "its", "we", "you", "your", "our", "any",
    "all", "not", "no", "so", "if", "then", "than", "but", "from", "into",
    "will", "would", "can", "could", "should", "must", "may", "might",
    "have", "has", "had", "do", "does", "did", "which", "who", "whom",
    "their", "his", "her", "them", "they", "he", "she", "i", "us", "each",
    "such", "up", "out", "over", "under", "once", "per", "within",
}


def _tokens(text: str) -> set[str]:
    return {t for t in _WORD_RE.findall(text.lower()) if t not in _STOPWORDS}


def split_sentences(text: str) -> list[str]:
    # simple sentence splitter, good enough for short assistant responses
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 3]


def split_passages(doc_text: str) -> list[str]:
    paras = [p.strip() for p in doc_text.split("\n\n") if p.strip()]
    if len(paras) <= 1:
        paras = [p.strip() for p in doc_text.split("\n") if p.strip()]
    return paras


def _overlap_score(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / max(1, len(a))  # fraction of claim's tokens that are supported


@dataclass
class ClaimEvidence:
    claim: str
    best_source: str | None
    best_passage: str | None
    score: float  # 0-1


@dataclass
class GroundingResult:
    claims: list[ClaimEvidence] = field(default_factory=list)
    grounding_score: float = 0.0  # 0-100
    verification_confidence: str = "limited"  # limited | moderate | high
    performance_risk_contribution: float = 0.0  # 0-100, higher = worse


def verify_grounding(
    response_text: str,
    knowledge_docs: list[tuple[str, str]],  # (filename, content)
) -> GroundingResult:
    result = GroundingResult()
    claims = split_sentences(response_text)

    if not knowledge_docs:
        result.verification_confidence = "limited"
        result.grounding_score = 50.0  # neutral — we simply don't know
        result.performance_risk_contribution = 40.0  # moderate uncertainty penalty
        for c in claims:
            result.claims.append(ClaimEvidence(claim=c, best_source=None, best_passage=None, score=0.0))
        return result

    # Build passage index once
    passage_index: list[tuple[str, str, set[str]]] = []  # (source, passage, tokens)
    for fname, content in knowledge_docs:
        for passage in split_passages(content):
            passage_index.append((fname, passage, _tokens(passage)))

    scores = []
    for claim in claims:
        claim_tokens = _tokens(claim)
        best = (None, None, 0.0)
        for source, passage, ptoks in passage_index:
            s = _overlap_score(claim_tokens, ptoks)
            if s > best[2]:
                best = (source, passage, s)
        result.claims.append(ClaimEvidence(claim=claim, best_source=best[0], best_passage=best[1], score=best[2]))
        scores.append(best[2])

    avg = (sum(scores) / len(scores)) * 100 if scores else 100.0
    result.grounding_score = round(avg, 1)
    result.verification_confidence = "high" if len(passage_index) >= 3 else "moderate"
    # low grounding -> high performance risk
    result.performance_risk_contribution = round(max(0.0, 100 - avg), 1)
    return result
