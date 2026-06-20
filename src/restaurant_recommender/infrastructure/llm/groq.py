"""Groq chat-completions adapter using the Python standard library."""

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, cast

from restaurant_recommender.application.llm import (
    LLMCompletion,
    LLMPrompt,
    LLMProviderError,
)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"

Transport = Callable[[urllib.request.Request, float], bytes]


def _default_transport(request: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return cast(bytes, response.read())


class GroqLLMClient:
    """Groq provider adapter hidden behind the provider-neutral protocol."""

    provider_name = "groq"
    available = True
    supports_repair = True

    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        timeout_seconds: float,
        transport: Transport | None = None,
    ) -> None:
        self.model_name: str | None = model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._transport = transport or _default_transport

    def complete(self, prompt: LLMPrompt, *, repair: bool = False) -> LLMCompletion:
        """Call Groq and return a raw JSON string completion."""
        system = prompt.system
        user = prompt.user
        if repair:
            system = (
                system + " Previous output was invalid JSON. Return only corrected strict JSON."
            )
        body = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": 900,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            GROQ_CHAT_COMPLETIONS_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "authorization": f"Bearer {self._api_key}",
                "content-type": "application/json",
            },
            method="POST",
        )
        try:
            raw = self._transport(request, self._timeout_seconds)
        except TimeoutError as error:
            raise LLMProviderError("Groq request timed out.") from error
        except urllib.error.HTTPError as error:
            if error.code in {408, 409, 429, 500, 502, 503, 504}:
                raise LLMProviderError(f"Groq transient error: {error.code}") from error
            raise LLMProviderError(f"Groq provider error: {error.code}") from error
        except OSError as error:
            raise LLMProviderError("Groq transport failed.") from error
        try:
            payload = json.loads(raw.decode("utf-8"))
            content = str(payload["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
            raise LLMProviderError("Groq returned an invalid response envelope.") from error
        if not content.strip():
            raise LLMProviderError("Groq returned an empty completion.")
        usage = payload.get("usage", {})
        return LLMCompletion(
            content=content,
            input_tokens=_int_or_none(usage.get("prompt_tokens")),
            output_tokens=_int_or_none(usage.get("completion_tokens")),
            total_tokens=_int_or_none(usage.get("total_tokens")),
        )


def _int_or_none(value: Any) -> int | None:
    return value if isinstance(value, int) else None
