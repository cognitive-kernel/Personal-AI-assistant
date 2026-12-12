"""Versioned HTTP client for the independent LLM Runtime service."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit


class ProgrammingLLMRuntimeError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool):
        super().__init__(message)
        self.retryable = bool(retryable)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LLMRuntimeClient:
    """Small standard-library client for LLM Runtime contract version 1."""

    def __init__(self, *, base_url: str | None = None, timeout_seconds: float | None = None, token: str | None = None):
        self.base_url = (base_url or os.getenv(
            "PROGRAMMING_LLM_API_BASE_URL", "http://127.0.0.1:8014"
        )).strip().rstrip("/")
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
        ):
            raise ProgrammingLLMRuntimeError("LLM Runtime endpoint must be an HTTP(S) origin.", retryable=False)
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ProgrammingLLMRuntimeError("Non-loopback LLM Runtime endpoints require HTTPS.", retryable=False)
        raw_timeout = timeout_seconds
        if raw_timeout is None:
            raw_timeout = os.getenv("PROGRAMMING_LLM_API_TIMEOUT_SECONDS", "120")
        try:
            self.timeout_seconds = float(raw_timeout)
        except (TypeError, ValueError) as exc:
            raise ProgrammingLLMRuntimeError("LLM Runtime timeout is invalid.", retryable=False) from exc
        if not 1 <= self.timeout_seconds <= 300:
            raise ProgrammingLLMRuntimeError("LLM Runtime timeout must be between 1 and 300 seconds.", retryable=False)
        self.token = token if token is not None else (os.getenv("PROGRAMMING_LLM_API_TOKEN", "").strip() or None)

    def chat(self, prompt: str, *, system_prompt: str) -> str:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 100_000:
            raise ProgrammingLLMRuntimeError("Programming prompt is invalid or too large.", retryable=False)
        payload = {
            "message": prompt,
            "purpose": "programming",
            "system_prompt": system_prompt,
        }
        request = urllib.request.Request(
            self.base_url + "/api/llm/v1/chat",
            data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Contract-Version": "1",
                **({"Authorization": "Bearer " + self.token} if self.token else {}),
            },
            method="POST",
        )
        try:
            with urllib.request.build_opener(_NoRedirect()).open(
                request, timeout=self.timeout_seconds
            ) as response:
                if response.status != 200:
                    raise ProgrammingLLMRuntimeError(
                        "LLM Runtime returned an unexpected response status.",
                        retryable=response.status >= 500 or response.status in {408, 429},
                    )
                raw = response.read(1_048_577)
                if len(raw) > 1_048_576:
                    raise ProgrammingLLMRuntimeError("LLM Runtime response exceeded the size limit.", retryable=False)
            result = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ProgrammingLLMRuntimeError(
                "LLM Runtime request was rejected or unavailable.",
                retryable=exc.code >= 500 or exc.code in {408, 429},
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProgrammingLLMRuntimeError("LLM Runtime is unavailable.", retryable=True) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProgrammingLLMRuntimeError("LLM Runtime returned an invalid response.", retryable=False) from exc
        answer = result.get("response") if isinstance(result, dict) else None
        if not isinstance(answer, str) or not answer.strip() or len(answer) > 500_000:
            raise ProgrammingLLMRuntimeError("LLM Runtime response contract is invalid.", retryable=False)
        return answer


__all__ = ["LLMRuntimeClient", "ProgrammingLLMRuntimeError"]
