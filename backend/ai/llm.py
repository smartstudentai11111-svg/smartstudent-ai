"""Transport for an OpenAI-compatible chat model.

The assistant talks to any endpoint that implements
``POST {base_url}/chat/completions`` with the OpenAI request/response shape:
the Freebuff API (default), OpenAI itself, or a local server such as Ollama
or llama.cpp. Credentials and the model name come from the environment, so the
same code runs unchanged against different providers.

Nothing here knows about retrieval or prompts; see
:mod:`backend.routers.chat` for how a conversation is assembled.
"""

from __future__ import annotations

import logging

import requests

from .. import config

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Raised when the chat provider is unreachable or rejects a request."""


class ChatLLM:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = (config.LLM_API_KEY if api_key is None else api_key).strip()
        self.base_url = (config.LLM_BASE_URL if base_url is None else base_url).rstrip("/")
        self.model = (config.LLM_MODEL if model is None else model).strip()
        self.temperature = config.LLM_TEMPERATURE if temperature is None else temperature
        self.max_tokens = config.LLM_MAX_TOKENS if max_tokens is None else max_tokens
        self.timeout = config.LLM_TIMEOUT_SECONDS if timeout is None else timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def describe(self) -> dict:
        return {
            "configured": self.configured,
            "provider": self.base_url,
            "model": self.model or None,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "key_variable": "LLM_API_KEY" if config.LLM_API_KEY else "OPENAI_API_KEY",
        }

    def complete(
        self,
        messages: list[dict],
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> dict:
        if not self.configured:
            raise LLMError(
                "No chat model is configured. Set LLM_API_KEY (or OPENAI_API_KEY) "
                "in smartstudent-ai/.env and restart the server."
            )

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
            "stream": False,
        }
        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise LLMError(
                f"Could not reach the chat provider at {self.base_url}: {exc}"
            ) from exc

        if response.status_code >= 400:
            raise LLMError(self._error_message(response))

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError("The chat provider returned a non-JSON response.") from exc
        if not isinstance(data, dict):
            raise LLMError("The chat provider returned an unexpected response shape.")

        choices = data.get("choices") or []
        if not choices:
            raise LLMError("The chat provider returned no choices.")
        message = choices[0].get("message") or {}
        answer = str(message.get("content") or "").strip()
        if not answer:
            raise LLMError("The chat provider returned an empty answer.")

        return {
            "answer": answer,
            "model": data.get("model") or self.model,
            "usage": data.get("usage") or {},
            "finish_reason": choices[0].get("finish_reason"),
        }

    @staticmethod
    def _error_message(response: requests.Response) -> str:
        detail = ""
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict):
            error = body.get("error")
            if isinstance(error, dict):
                detail = str(error.get("message") or "")
            elif error:
                detail = str(error)
            if not detail:
                detail = str(body.get("detail") or body.get("message") or "")
        if not detail:
            detail = response.text[:300]
        suffix = f": {detail}" if detail else ""
        return f"The chat provider rejected the request (HTTP {response.status_code}){suffix}"
