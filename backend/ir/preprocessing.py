"""Text preprocessing pipeline used by every retrieval system.

Pipeline (applied identically to documents and queries):
    1. NLTK ``wordpunct_tokenize`` tokenisation
    2. lowercasing
    3. British -> American spelling normalisation (small curated map)
    4. stop-word removal (NLTK English list, with an offline fallback)
    5. Porter stemming

The exact same pipeline is used for indexing and querying. Applying different
pipelines on the two sides (e.g. stemming only one of them) is a classic
irreproducible-results bug, so this module is the single source of truth.
"""

from __future__ import annotations

import logging
from nltk.stem import PorterStemmer
from nltk.tokenize import wordpunct_tokenize

log = logging.getLogger(__name__)

# Spelling variants that would otherwise stem to different tokens, splitting
# related documents across the vocabulary (normalisation -> normalis,
# normalization -> normal). Normalising the spelling keeps both forms aligned.
SPELLING_VARIANTS: dict[str, str] = {
    "normalisation": "normalization",
    "normalise": "normalize",
    "normalised": "normalized",
    "normalising": "normalizing",
    "organise": "organize",
    "organised": "organized",
    "organising": "organizing",
    "organisation": "organization",
    "analyse": "analyze",
    "analysed": "analyzed",
    "analysing": "analyzing",
    "behaviour": "behavior",
    "behaviours": "behaviors",
    "colour": "color",
    "modelling": "modeling",
    "modelled": "modeled",
    "labelled": "labeled",
    "summarise": "summarize",
    "summarised": "summarized",
    "recognise": "recognize",
    "optimise": "optimize",
    "optimised": "optimized",
    "minimise": "minimize",
    "minimised": "minimized",
    "maximise": "maximize",
    "maximised": "maximized",
    "generalise": "generalize",
    "generalisation": "generalization",
}

# Used only if the NLTK stop-word corpus is unavailable (no network on first
# run). Deliberately small and conservative so behaviour stays predictable.
FALLBACK_STOPWORDS: frozenset[str] = frozenset(
    """
    a about above after again against all am an and any are aren't as at be because
    been before being below between both but by can cannot could did do does doing
    down during each few for from further had has have having he her here hers
    herself him himself his how i if in into is it its itself me more most my myself
    no nor not of off on once only or other ought our ours ourselves out over own
    same she should so some such than that the their theirs them themselves then
    there these they this those through to too under until up very was we were what
    when where which while who whom why with would you your yours yourself
    """.split()
)


class Preprocessor:
    """Stateful, reusable preprocessor (stop-word set and stemmer are loaded once)."""

    def __init__(self, use_stopwords: bool = True, use_stemming: bool = True) -> None:
        self.use_stopwords = use_stopwords
        self.use_stemming = use_stemming
        self._stemmer = PorterStemmer()
        self._stopwords, self.stopword_source = self._load_stopwords()

    @staticmethod
    def _load_stopwords() -> tuple[frozenset[str], str]:
        try:
            from nltk.corpus import stopwords as nltk_stopwords

            words = frozenset(nltk_stopwords.words("english"))
            if not words:
                raise LookupError("empty corpus")
            return words, "nltk"
        except LookupError:
            log.warning(
                "NLTK stop-word corpus missing; using the bundled fallback list. "
                "Run: python -c \"import nltk; nltk.download('stopwords')\""
            )
            return FALLBACK_STOPWORDS, "fallback"

    def _normalise(self, token: str) -> str:
        token = SPELLING_VARIANTS.get(token, token)
        return self._stemmer.stem(token) if self.use_stemming else token

    def tokenize(self, text: str) -> list[str]:
        """Raw tokens (lowercased, punctuation split off). No filtering."""
        return [t for t in wordpunct_tokenize(text.lower()) if any(ch.isalnum() for ch in t)]

    def process(self, text: str) -> list[str]:
        """Full pipeline for indexing a document field."""
        out: list[str] = []
        for token in self.tokenize(text):
            if self.use_stopwords and token in self._stopwords:
                continue
            if len(token) < 2 and not token.isdigit():
                continue
            normalised = self._normalise(token)
            if self.use_stopwords and normalised in self._stopwords:
                continue
            out.append(normalised)
        return out

    def process_query(self, text: str) -> list[str]:
        """Queries run through the identical pipeline (kept as a named alias)."""
        return self.process(text)

    def stem(self, token: str) -> str:
        return self._normalise(token.lower())
