"""AI Learning-owned bounded HTTP adapter for Ollama embeddings."""
from __future__ import annotations

import ipaddress
import json
import math
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from typing import Any

_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_MAX_TEXTS = 32
_MAX_TEXT_CHARS = 6000
_MAX_VECTOR_DIMENSIONS = 8192


class OllamaEmbeddingUnavailable(RuntimeError):
    """The optional Ollama embedding service is unavailable or returned invalid data."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str:
    raw = os.getenv(
        "AI_LEARNING_OLLAMA_BASE_URL",
        os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
    ).strip()
    try:
        parsed = urlsplit(raw)
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or port == 0
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname.casefold() == "localhost"
        if parsed.scheme == "http" and not loopback:
            raise ValueError
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError as exc:
        raise OllamaEmbeddingUnavailable("AI Learning Ollama endpoint configuration is invalid.") from exc


def _timeout() -> float:
    try:
        value = float(os.getenv("AI_LEARNING_OLLAMA_TIMEOUT_SECONDS", "8"))
    except (TypeError, ValueError):
        value = 8.0
    if not math.isfinite(value):
        value = 8.0
    return min(max(value, 1.0), 30.0)


def embed(texts: list[str], *, model: str) -> list[list[float]]:
    """Generate embeddings through Ollama's versioned public HTTP API."""
    if not isinstance(texts, list) or not 1 <= len(texts) <= _MAX_TEXTS:
        raise ValueError(f"Embedding input must contain between 1 and {_MAX_TEXTS} texts.")
    normalized: list[str] = []
    for value in texts:
        if not isinstance(value, str) or not value.strip() or len(value) > _MAX_TEXT_CHARS:
            raise ValueError(f"Each embedding input must contain 1–{_MAX_TEXT_CHARS} characters.")
        normalized.append(value.strip())
    if not isinstance(model, str) or not model.strip() or len(model) > 200:
        raise ValueError("Embedding model name is invalid.")

    payload = {"model": model.strip(), "input": normalized}
    request = urllib.request.Request(
        _origin() + "/api/embed",
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        opener = urllib.request.build_opener(_NoRedirect(), urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=_timeout()) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise OllamaEmbeddingUnavailable("Ollama embedding response exceeded the size limit.")
        result: Any = json.loads(raw.decode("utf-8"))
    except OllamaEmbeddingUnavailable:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError, urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise OllamaEmbeddingUnavailable(
            f"Ollama embedding request failed ({type(exc).__name__})."
        ) from exc

    embeddings = result.get("embeddings") if isinstance(result, dict) else None
    if not isinstance(embeddings, list) or len(embeddings) != len(normalized):
        raise OllamaEmbeddingUnavailable("Ollama returned an unexpected embedding count.")
    validated: list[list[float]] = []
    dimension: int | None = None
    for vector in embeddings:
        if not isinstance(vector, list) or not vector or len(vector) > _MAX_VECTOR_DIMENSIONS:
            raise OllamaEmbeddingUnavailable("Ollama returned an invalid embedding vector.")
        values: list[float] = []
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise OllamaEmbeddingUnavailable("Ollama returned a non-finite or non-numeric embedding value.")
            values.append(float(value))
        if dimension is None:
            dimension = len(values)
        elif len(values) != dimension:
            raise OllamaEmbeddingUnavailable("Ollama returned embeddings with inconsistent dimensions.")
        validated.append(values)
    return validated


__all__ = ["OllamaEmbeddingUnavailable", "embed"]
