"""Grounding safeguards for generated answers.

The rule for this project is simple: an answer may only contain academic facts
that are literally present in the retrieved context. The checks here are
deliberately conservative and cheap:

* course codes (``CS301``), four-digit years and explicit calendar dates are
  extracted from the generated answer and must also appear in the context;
* empty, meta or refusal-style outputs count as abstentions.

When a check fails, the assistant discards the generated text and uses the
extractive answer instead, and reports why. It never edits a model answer to
make it *look* grounded.
"""

from __future__ import annotations

import re

# Profanity / insults (Arabic + English). Matched as whole words, case-insensitive.
PROFANITY_WORDS = {
    # English
    "fuck", "shit", "bitch", "asshole", "bastard", "damn", "dick", "pussy",
    "cunt", "whore", "slut", "idiot", "stupid", "moron", "retard", "loser",
    "hate", "kill", "die",
    # Arabic (common insults/profanity)
    "لعنة", "لعنتك", "ابن", "كلب", "حمار", "غبي", "احمق", "قذر", "وسخ",
    "كس", "طيز", "زب", "عاهرة", "شرموطة", "منيوك", "منيوكة", "ياكلب",
    "ياحمار", "ياغبي", "يااحمق", "ياقذر", "ياوسخ", "fuck", "shit",
}


def contains_profanity(text: str) -> bool:
    """Return True if the text contains profanity/insults."""
    lowered = (text or "").lower()
    # Tokenize on non-word characters (keep Arabic letters).
    tokens = re.findall(r"[\w\u0600-\u06FF]+", lowered)
    token_set = set(tokens)
    if token_set & PROFANITY_WORDS:
        return True
    # Substring check for Arabic phrases that may be multi-token.
    for word in PROFANITY_WORDS:
        if len(word) >= 4 and word in lowered:
            return True
    return False

COURSE_CODE_RE = re.compile(r"\b[A-Z]{2,4}\d{3}\b")
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
DATE_RE = re.compile(
    r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\b",
    re.IGNORECASE,
)
ABSTENTION_MARKERS = (
    "not found",
    "cannot find",
    "can't find",
    "no information",
    "not enough information",
    "does not contain",
    "unable to answer",
    "i don't know",
)


def extract_facts(text: str) -> set[str]:
    """Facts that must be traceable to the context."""
    facts: set[str] = set()
    for pattern in (COURSE_CODE_RE, YEAR_RE, DATE_RE):
        facts.update(match.strip().lower() for match in pattern.findall(text))
    return facts


def unsupported_facts(answer: str, context: str) -> list[str]:
    """Return the facts in the answer that do not occur in the context."""
    context_facts = extract_facts(context)
    # Compare against the raw context as well: a date written "2026-11-18" in
    # the metadata supports "18 November 2026" only if both spellings are
    # present, so keep the check strict instead of fuzzy-matching.
    haystack = context.lower()
    failing = []
    for fact in sorted(extract_facts(answer)):
        if fact in context_facts:
            continue
        if re.fullmatch(r"\d{4}", fact) and fact in haystack:
            continue
        failing.append(fact)
    return failing


def is_abstention(answer: str) -> bool:
    lowered = answer.strip().lower()
    if len(lowered) < 3:
        return True
    return any(marker in lowered for marker in ABSTENTION_MARKERS)
