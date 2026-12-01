"""Offline chat model: a real conversation with no API key.

``Qwen2.5-1.5B-Instruct`` runs on the local CPU through transformers. It is
loaded lazily - a background thread warms it during startup - and it receives
exactly the same chat messages the hosted provider would receive, so the
assistant behaves the same with or without a network account.

If the model cannot be loaded (no disk space, missing weights, no torch) the
error is kept and reported through :meth:`describe`; the router then falls back
to quoting documents.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from .. import config

log = logging.getLogger(__name__)

# Imported once, in the main thread: transformers' lazy module system is not
# safe when two threads import from it at the same time, and the semantic
# retriever loads its own model in a background thread.
_TORCH = None
_AutoModelForCausalLM = None
_AutoTokenizer = None
_pipeline = None
_IMPORT_ERROR: str | None = None

def _weights_present(model_name: str, cache_dir: Path) -> bool:
    folder = Path(cache_dir) / f"models--{model_name.replace('/', '--')}"
    try:
        return any(folder.glob("snapshots/*"))
    except OSError:  # pragma: no cover - unreadable cache
        return False


# Import when the model is enabled, or when its weights are on disk so a failed
# hosted call can still be answered offline.
if config.LOCAL_CHAT_ENABLED or _weights_present(
    config.LOCAL_CHAT_MODEL, config.CACHE_DIR / "hf"
):
    try:
        import torch as _TORCH
        from transformers import (
            AutoModelForCausalLM as _AutoModelForCausalLM,
            AutoTokenizer as _AutoTokenizer,
            pipeline as _pipeline,
        )
    except Exception as exc:  # noqa: BLE001 - reported through describe()
        _IMPORT_ERROR = f"{type(exc).__name__}: {exc}"
        log.warning("Local chat imports failed: %s", _IMPORT_ERROR)


class LocalChatError(RuntimeError):
    """Raised when the local model is disabled, unavailable or fails."""


class LocalChat:
    def __init__(
        self,
        model_name: str | None = None,
        cache_dir: Path | str | None = None,
        enabled: bool | None = None,
        max_new_tokens: int | None = None,
    ) -> None:
        self.model_name = model_name or config.LOCAL_CHAT_MODEL
        self.cache_dir = Path(cache_dir) if cache_dir else config.CACHE_DIR / "hf"
        self.enabled = config.LOCAL_CHAT_ENABLED if enabled is None else enabled
        self.max_new_tokens = max_new_tokens or config.LOCAL_CHAT_MAX_TOKENS
        self._pipeline = None
        self._error: str | None = _IMPORT_ERROR
        self._lock = threading.Lock()
        self._loading = False
        self._state = "disabled" if not self.enabled else "not_loaded"
        self.load_seconds: float | None = None

    # -- lifecycle -------------------------------------------------------
    @property
    def ready(self) -> bool:
        return self._pipeline is not None

    @property
    def installed(self) -> bool:
        """True when the weights are already downloaded on this machine."""
        return _weights_present(self.model_name, self.cache_dir)

    def enable_fallback(self) -> bool:
        """Use the downloaded model when the hosted provider fails."""
        if self.enabled:
            return True
        if not self.installed:
            return False
        self.enabled = True
        self._error = None
        self._state = "not_loaded"
        return True

    def describe(self) -> dict:
        return {
            "available": self.enabled,
            "model": self.model_name,
            "status": self._state,
            "loaded": self.ready,
            "load_seconds": self.load_seconds,
            "error": self._error,
            "max_tokens": self.max_new_tokens,
        }

    def warm(self) -> None:
        """Load in a background thread so the first message is not the load."""
        if not self.enabled or self.ready or self._loading:
            return
        self._loading = True
        threading.Thread(target=self._load, name="local-chat-warmup", daemon=True).start()

    def _load(self) -> bool:
        if not self.enabled:
            return False
        if self.ready:
            return True
        with self._lock:
            if self.ready:
                return True
            if self._error is not None:
                return False
            self._state = "loading"
            started = time.perf_counter()
            try:
                if _IMPORT_ERROR is not None:
                    raise RuntimeError(_IMPORT_ERROR)
                torch = _TORCH
                if config.LOCAL_CHAT_THREADS:
                    torch.set_num_threads(config.LOCAL_CHAT_THREADS)

                log.info("Loading local chat model %s (CPU)", self.model_name)
                tokenizer = _AutoTokenizer.from_pretrained(
                    self.model_name, cache_dir=str(self.cache_dir)
                )
                model = _AutoModelForCausalLM.from_pretrained(
                    self.model_name,
                    cache_dir=str(self.cache_dir),
                    dtype=torch.float32,
                    low_cpu_mem_usage=True,
                )
                model.eval()
                self._pipeline = _pipeline(
                    "text-generation",
                    model=model,
                    tokenizer=tokenizer,
                    device=-1,
                )
                self.load_seconds = round(time.perf_counter() - started, 1)
                self._state = "ready"
                log.info("Local chat model ready in %.1fs", self.load_seconds)
                return True
            except Exception as exc:  # noqa: BLE001 - surfaced in the API response
                self._error = f"{type(exc).__name__}: {exc}"
                self._state = "unavailable"
                log.warning("Local chat model unavailable: %s", self._error)
                return False
            finally:
                self._loading = False

    # -- generation ------------------------------------------------------
    def complete(self, messages: list[dict], max_new_tokens: int | None = None) -> dict:
        if not self.enabled:
            raise LocalChatError("The local chat model is disabled.")
        if not self._load():
            raise LocalChatError(self._error or "The local chat model could not be loaded.")
        assert self._pipeline is not None

        tokenizer = self._pipeline.tokenizer
        prompt = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        started = time.perf_counter()
        try:
            # Greedy decoding: a 1.5B model drifts into mixed languages when it
            # samples, and a deterministic answer is easier to trust.
            output = self._pipeline(
                prompt,
                max_new_tokens=max_new_tokens or self.max_new_tokens,
                do_sample=False,
                repetition_penalty=1.05,
                pad_token_id=tokenizer.eos_token_id,
                return_full_text=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise LocalChatError(f"{type(exc).__name__}: {exc}") from exc

        answer = str((output[0] or {}).get("generated_text") or "").strip()
        if not answer:
            raise LocalChatError("The local model returned an empty answer.")
        return {
            "answer": answer,
            "model": self.model_name,
            "usage": {"latency_ms": round((time.perf_counter() - started) * 1000)},
            "finish_reason": "stop",
        }
