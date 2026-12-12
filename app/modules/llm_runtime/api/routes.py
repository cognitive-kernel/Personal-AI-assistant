"""Versioned HTTP routes for module-owned inference and diagnostics."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from ..adapters import ollama
from .security import require_loopback_client

router = APIRouter(
    prefix="/api/llm/v1",
    tags=["llm-runtime"],
    dependencies=[Depends(require_loopback_client)],
)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=12000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)
    system_prompt: str | None = Field(default=None, max_length=8000)
    purpose: Literal["chat", "learning", "programming", "factual_review", "research_plan"] = "chat"
    model_override: str | None = Field(default=None, max_length=200)
    num_predict: int | None = Field(default=None, ge=1, le=8192)
    num_ctx_override: int | None = Field(default=None, ge=512, le=262144)


class EmbeddingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texts: list[str] = Field(min_length=1, max_length=32)
    model: str | None = Field(default=None, max_length=200)


def _provider_error(exc: Exception) -> HTTPException:
    retryable = bool(getattr(exc, "retryable", False))
    return HTTPException(status_code=503 if retryable else 422, detail="LLM provider request failed.")


@router.get("/health")
def provider_health() -> dict:
    return ollama.health()


@router.get("/models")
def models() -> dict:
    try:
        return {"models": ollama.list_models()}
    except (ollama.OllamaError, ValueError) as exc:
        raise _provider_error(exc) from None


@router.get("/models/{model}")
def model_details(model: str, context_tokens: int | None = Query(default=None, ge=512, le=262144)) -> dict:
    try:
        return ollama.model_details(model, context_tokens=context_tokens)
    except (ollama.OllamaError, ValueError) as exc:
        raise _provider_error(exc) from None


@router.post("/chat")
def chat(request: ChatRequest) -> dict:
    try:
        response = ollama.chat(
            request.message,
            [item.model_dump() for item in request.history],
            request.system_prompt,
            purpose=request.purpose,
            model_override=request.model_override,
            num_predict=request.num_predict,
            num_ctx_override=request.num_ctx_override,
        )
        return {"response": response}
    except (ollama.OllamaError, ValueError) as exc:
        raise _provider_error(exc) from None


@router.post("/embeddings")
def embeddings(request: EmbeddingsRequest) -> dict:
    try:
        return {"embeddings": ollama.embed(request.texts, model=request.model)}
    except (ollama.OllamaError, ValueError) as exc:
        raise _provider_error(exc) from None


@router.get("/runtime-diagnostics")
def runtime_diagnostics(
    model: str | None = None,
    context_tokens: int | None = Query(default=None, ge=512, le=262144),
    purpose: Literal["chat", "learning", "programming", "factual_review", "research_plan"] = "chat",
) -> dict:
    try:
        return ollama.runtime_diagnostics(model=model, context_tokens=context_tokens, purpose=purpose)
    except (ollama.OllamaError, ValueError) as exc:
        raise _provider_error(exc) from None
