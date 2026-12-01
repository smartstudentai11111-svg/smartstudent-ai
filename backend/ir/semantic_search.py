"""System C (part 1): dense semantic retrieval with sentence-transformer embeddings.

Model: ``sentence-transformers/all-MiniLM-L6-v2`` (Apache-2.0, 384 dimensions,
about 90 MB on disk, designed for CPU inference). Documents and queries are
encoded into the same vector space; relevance is the cosine similarity of
L2-normalised vectors, i.e. the dot product.

Embeddings are cached in ``data/cache`` and invalidated by a content hash, so
editing one document does not force re-encoding every other document.

Honesty note: if the model cannot be imported or downloaded, this module
reports ``status="unavailable"`` with the underlying error. It never fabricates
semantic scores.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from pathlib import Path
from typing import Sequence

import numpy as np

from .preprocessing import Preprocessor
from .types import DocumentRecord, ScoredDoc

log = logging.getLogger(__name__)


def _content_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


class SemanticSearcher:
    name = "semantic"

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        cache_dir: Path | None = None,
        enabled: bool = True,
        preprocessor: Preprocessor | None = None,
    ) -> None:
        self.model_name = model_name
        # Sharing the preprocessor avoids reloading the NLTK stop-word corpus
        # on every query (measurable in the per-query latency).
        self.preprocessor = preprocessor or Preprocessor()
        self._tokens: dict[str, set[str]] = {}
        self.cache_dir = Path(cache_dir) if cache_dir else Path("data/cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.enabled = enabled
        self._model = None
        self._error: str | None = None
        self._docs: list[DocumentRecord] = []
        self._doc_ids: list[str] = []
        self._matrix: np.ndarray | None = None
        self._hashes: list[str] = []
        self._lock = threading.Lock()
        self.build_time_ms: float = 0.0
        self.last_index_source = "none"

    # -- model lifecycle -------------------------------------------------
    def ensure_loaded(self) -> bool:
        """Load the model once. Returns True when semantic search is usable."""
        if not self.enabled:
            self._error = "Semantic retrieval disabled by configuration (SMARTSTUDENT_ENABLE_SEMANTIC=0)."
            return False
        if self._model is not None:
            return True
        if self._error is not None:
            return False
        with self._lock:
            if self._model is not None:
                return True
            if self._error is not None:
                return False
            try:
                from sentence_transformers import SentenceTransformer

                log.info("Loading sentence-transformer model %s", self.model_name)
                self._model = SentenceTransformer(
                    self.model_name, cache_folder=str(self.cache_dir / "hf")
                )
                log.info("Semantic model ready")
                return True
            except Exception as exc:  # noqa: BLE001 - surfaced to the UI verbatim
                self._error = f"{type(exc).__name__}: {exc}"
                log.warning("Semantic search unavailable: %s", self._error)
                return False

    @property
    def status(self) -> str:
        if self._error:
            return "unavailable"
        if self._model is not None:
            return "ready"
        return "not_loaded"

    @property
    def available(self) -> bool:
        return self._model is not None

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def dimension(self) -> int | None:
        if self._matrix is not None:
            return int(self._matrix.shape[1])
        return None

    # -- indexing --------------------------------------------------------
    def _cache_path(self) -> Path:
        slug = self.model_name.replace("/", "__").replace("-", "_")
        return self.cache_dir / f"embeddings_{slug}.npz"

    def build(
        self,
        documents: Sequence[DocumentRecord],
        tokens_by_doc: dict[str, list[str]] | None = None,
    ) -> bool:
        """Encode the corpus (or load it from cache). Returns True on success."""
        if not self.ensure_loaded():
            return False
        assert self._model is not None

        started = time.perf_counter()
        self._docs = list(documents)
        self._doc_ids = [d.doc_id for d in self._docs]
        texts = [f"{d.title}. {d.body}" for d in self._docs]
        self._hashes = [_content_hash(t) for t in texts]
        if tokens_by_doc is not None:
            self._tokens = {
                doc_id: set(tokens) for doc_id, tokens in tokens_by_doc.items()
            }
        else:
            self._tokens = {}
            for doc in self._docs:
                self._tokens[doc.doc_id] = set(
                    self.preprocessor.process(f"{doc.title}. {doc.body}")
                )
        self._matrix = None  # force the cache check against the current doc set

        cached = self._load_cache()
        if cached is not None:
            self._matrix, self.last_index_source = cached, "cache"
        else:
            assert texts, "cannot build a semantic index over an empty corpus"
            vectors = self._model.encode(
                texts,
                batch_size=32,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            self._matrix = np.asarray(vectors, dtype=np.float32)
            self.last_index_source = "encoded"
            self._save_cache()

        self.build_time_ms = round((time.perf_counter() - started) * 1000, 2)
        log.info(
            "Semantic index %s: %d docs in %.2f ms",
            self.last_index_source,
            len(self._doc_ids),
            self.build_time_ms,
        )
        return True

    def _load_cache(self) -> np.ndarray | None:
        path = self._cache_path()
        if not path.exists():
            return None
        try:
            data = np.load(path, allow_pickle=False)
            ids = json.loads(str(data["ids"].item()))
            hashes = json.loads(str(data["hashes"].item()))
            matrix = data["matrix"]
            if ids == self._doc_ids and hashes == self._hashes and matrix.shape[0] == len(ids):
                return matrix.astype(np.float32)
            log.info("Embedding cache stale; re-encoding corpus")
        except Exception as exc:  # noqa: BLE001 - a corrupt cache is not fatal
            log.warning("Could not read embedding cache (%s); re-encoding", exc)
        return None

    def _save_cache(self) -> None:
        if self._matrix is None:
            return
        try:
            np.savez_compressed(
                self._cache_path(),
                matrix=self._matrix,
                ids=np.array(json.dumps(self._doc_ids)),
                hashes=np.array(json.dumps(self._hashes)),
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not write embedding cache: %s", exc)

    # -- retrieval -------------------------------------------------------
    def search(
        self, query: str, top_k: int = 10, allowed_doc_ids: set[str] | None = None
    ) -> list[ScoredDoc]:
        if self._matrix is None or not self.ensure_loaded():
            return []
        assert self._model is not None
        query_vector = self._model.encode(
            [query], convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False
        )[0]
        scores = self._matrix @ np.asarray(query_vector, dtype=np.float32)

        raw_terms = self.preprocessor.process_query(query)

        order = np.argsort(-scores)
        results: list[ScoredDoc] = []
        for idx in order:
            doc_id = self._doc_ids[int(idx)]
            if allowed_doc_ids is not None and doc_id not in allowed_doc_ids:
                continue
            score = float(scores[int(idx)])
            if score <= 0:
                break
            doc_tokens = self._tokens.get(doc_id, set())
            results.append(
                ScoredDoc(
                    doc_id=doc_id,
                    score=round(score, 4),
                    matched_terms=[t for t in raw_terms if t in doc_tokens],
                    semantic_score=round(score, 4),
                )
            )
            if len(results) >= top_k:
                break
        return results

    def metadata(self) -> dict:
        return {
            "status": self.status,
            "model": self.model_name,
            "dimensions": self.dimension,
            "documents_indexed": len(self._doc_ids),
            "index_source": self.last_index_source,
            "cache_file": str(self._cache_path()),
            "error": self._error,
        }
