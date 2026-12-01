"""Grounded answer generation: retrieval first, generation second.

Two answer strategies are implemented.

Extractive (always available, default)
    Selects sentences from the retrieved documents that overlap the query,
    quotes them verbatim and cites the source document. No model is required,
    nothing can be invented, and the answer is inspectable.

Generative (optional, ``SMARTSTUDENT_GENERATOR=flan-t5``)
    ``google/flan-t5-base`` (Apache-2.0, ~1 GB) is prompted with the retrieved
    passages and asked to answer only from them. Its output is validated by
    :mod:`backend.ai.guardrails`; if any course code, year or explicit date in
    the generated answer is absent from the context, the answer is rejected and
    the extractive answer is returned instead, with the reason recorded.

The response always reports which strategy produced the answer. Retrieval
results are returned separately by the API, so the reader can audit them.
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ..ir.preprocessing import Preprocessor
from .guardrails import is_abstention, unsupported_facts

log = logging.getLogger(__name__)

NO_INFORMATION = (
    "I could not find relevant information in your academic documents for this question. "
    "Try rephrasing it, or add the document that contains the answer."
)

QUERY_TERMS_HINT = (
    "The retrieved documents do not restate the question directly, so here are the most "
    "relevant excerpts instead of a synthesised answer."
)


@dataclass
class ContextDoc:
    doc_id: str
    title: str
    content: str
    category: str = ""
    course: str | None = None
    due_date: str | None = None


def _split_sentences(text: str) -> list[str]:
    # A small sentence splitter is enough for the short academic documents and
    # avoids the NLTK punkt download on a fresh machine.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 20]


def _human_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value).strftime("%d %B %Y").lstrip("0")
    except ValueError:
        return value


class AnswerGenerator:
    def __init__(
        self,
        requested_mode: str = "extractive",
        model_name: str = "google/flan-t5-base",
        cache_dir: Path | str | None = None,
    ) -> None:
        self.requested_mode = requested_mode if requested_mode in {"extractive", "flan-t5"} else "extractive"
        self.model_name = model_name
        self.cache_dir = Path(cache_dir) if cache_dir else Path("data/cache/hf")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._preprocessor = Preprocessor()
        self._pipeline = None
        self._model_error: str | None = None
        self._lock = threading.Lock()
        self._load_attempted = False

    # -- model lifecycle -------------------------------------------------
    def _ensure_model(self) -> bool:
        if self.requested_mode != "flan-t5":
            return False
        if self._pipeline is not None:
            return True
        if self._model_error is not None:
            return False
        with self._lock:
            if self._pipeline is not None:
                return True
            if self._model_error is not None:
                return False
            self._load_attempted = True
            try:
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline

                log.info("Loading answer-generation model %s", self.model_name)
                tokenizer = AutoTokenizer.from_pretrained(
                    self.model_name, cache_dir=str(self.cache_dir)
                )
                model = AutoModelForSeq2SeqLM.from_pretrained(
                    self.model_name, cache_dir=str(self.cache_dir)
                )
                self._pipeline = pipeline(
                    "text2text-generation", model=model, tokenizer=tokenizer, device=-1
                )
                log.info("Answer-generation model ready")
                return True
            except Exception as exc:  # noqa: BLE001 - surfaced in the API response
                self._model_error = f"{type(exc).__name__}: {exc}"
                log.warning("Generative answering unavailable: %s", self._model_error)
                return False

    @property
    def active_mode(self) -> str:
        return "flan-t5" if self._pipeline is not None else "extractive"

    def describe(self) -> dict:
        return {
            "requested_mode": self.requested_mode,
            "active_mode": self.active_mode,
            "model": self.model_name if self.requested_mode == "flan-t5" else None,
            "model_loaded": self._pipeline is not None,
            "error": self._model_error,
        }

    # -- extractive strategy ---------------------------------------------
    def _score_sentences(self, query: str, contexts: list[ContextDoc]) -> list[tuple[float, str, ContextDoc]]:
        terms = set(self._preprocessor.process_query(query))
        temporal = any(
            word in query.lower()
            for word in ("when", "deadline", "due", "date", "week", "before", "exam", "upcoming")
        )
        scored: list[tuple[float, str, ContextDoc]] = []
        for context in contexts:
            for sentence in _split_sentences(context.content):
                tokens = set(self._preprocessor.process(sentence))
                overlap = len(terms & tokens)
                if overlap == 0:
                    continue
                score = float(overlap)
                if temporal and re.search(r"\b\d{1,2}\b|\b\d{4}\b", sentence):
                    score += 0.5
                scored.append((score, sentence, context))
        scored.sort(key=lambda item: (-item[0], item[2].doc_id))
        return scored

    def _extractive(self, query: str, contexts: list[ContextDoc]) -> dict:
        if not contexts:
            return {
                "answer": NO_INFORMATION,
                "grounded": False,
                "no_answer": True,
                "citations": [],
                "strategy": "abstain",
                "notes": ["No documents were retrieved."],
            }

        scored = self._score_sentences(query, contexts)
        notes: list[str] = []
        chosen: list[tuple[str, ContextDoc]] = []
        per_doc: dict[str, int] = {}
        for _, sentence, context in scored:
            if per_doc.get(context.doc_id, 0) >= 2:
                continue
            chosen.append((sentence, context))
            per_doc[context.doc_id] = per_doc.get(context.doc_id, 0) + 1
            if len(chosen) >= 3:
                break

        if not chosen:
            # No sentence overlaps the query: quote the opening of the best
            # retrieved document and label it as an excerpt, not an answer.
            notes.append(QUERY_TERMS_HINT)
            top = contexts[0]
            opening = " ".join(_split_sentences(top.content)[:2]) or top.content[:280]
            chosen = [(opening, top)]

        lines = [f"- {sentence} [{context.doc_id}]" for sentence, context in chosen]
        answer = "Based on the retrieved documents:\n" + "\n".join(lines)

        dates = []
        seen_dates = set()
        for context in contexts:
            human = _human_date(context.due_date)
            if human and context.doc_id not in seen_dates:
                dates.append(f"{context.doc_id} ({context.title}): {human}")
                seen_dates.add(context.doc_id)
        if dates:
            answer += "\n\nRecorded dates:\n" + "\n".join(f"- {line}" for line in dates)

        citations = []
        for context in contexts:
            if any(context.doc_id == c.doc_id for _, c in chosen):
                citations.append({"doc_id": context.doc_id, "title": context.title})

        return {
            "answer": answer,
            "grounded": True,
            "no_answer": False,
            "citations": citations,
            "strategy": "extractive",
            "notes": notes,
        }

    # -- generative strategy ---------------------------------------------
    def _generative(self, query: str, contexts: list[ContextDoc]) -> dict | None:
        if not self._ensure_model():
            return None
        assert self._pipeline is not None

        context_text = ""
        for context in contexts:
            block = f"[{context.doc_id}] {context.title}: {context.content[:700]}\n"
            if len(context_text) + len(block) > 2400:
                break
            context_text += block

        prompt = (
            "Answer the question using only the context below. "
            "If the answer is not in the context, reply 'not found'. "
            "Use short sentences and do not invent dates or requirements.\n\n"
            f"Context:\n{context_text}\nQuestion: {query}\nAnswer:"
        )
        try:
            output = self._pipeline(prompt, max_new_tokens=96, do_sample=False)[0]["generated_text"]
        except Exception as exc:  # noqa: BLE001
            log.warning("Generation failed: %s", exc)
            return None

        answer = str(output).strip()
        if is_abstention(answer):
            return {
                "rejected": True,
                "reason": "The model abstained ('not found'), so the extractive answer is used.",
            }
        failing = unsupported_facts(answer, context_text)
        if failing:
            return {
                "rejected": True,
                "reason": (
                    "Generated answer contained facts absent from the retrieved context "
                    f"({', '.join(failing)}); it was discarded."
                ),
            }

        sources = "\n\nSources:\n" + "\n".join(
            f"- {context.doc_id} - {context.title}" for context in contexts
        )
        return {
            "answer": answer + sources,
            "grounded": True,
            "no_answer": False,
            "citations": [
                {"doc_id": context.doc_id, "title": context.title} for context in contexts
            ],
            "strategy": "flan-t5",
            "notes": ["Generated by the local flan-t5 model and validated against the context."],
        }

    # -- public API ------------------------------------------------------
    def generate(self, query: str, contexts: list[ContextDoc]) -> dict:
        base = self._extractive(query, contexts)
        if self.requested_mode != "flan-t5" or not contexts:
            base["requested_mode"] = self.requested_mode
            base["model"] = None
            return base

        result = self._generative(query, contexts)
        if result is None or result.get("rejected"):
            fallback = self._extractive(query, contexts)
            fallback["requested_mode"] = self.requested_mode
            fallback["model"] = self.model_name
            fallback["strategy"] = "extractive_fallback"
            fallback["notes"] = list(fallback["notes"]) + [
                result["reason"] if result and result.get("reason") else
                (self._model_error or "The generative model could not be loaded.")
            ]
            return fallback

        result["requested_mode"] = self.requested_mode
        result["model"] = self.model_name
        return result
