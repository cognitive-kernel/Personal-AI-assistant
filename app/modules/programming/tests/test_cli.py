from __future__ import annotations

import io
import json

from programming import cli
from programming.adapters.llm_runtime import ProgrammingLLMRuntimeError


def test_cli_reads_json_and_writes_result(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO('{"instruction":"write a test"}'))
    monkeypatch.setattr(
        cli, "execute_assistance",
        lambda payload, *, max_context_chars: {
            "reply": "draft", "execution_performed": False,
            "received": payload["instruction"], "limit": max_context_chars,
        },
    )
    assert cli.main(["--max-context-chars", "4000"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["reply"] == "draft"
    assert output["received"] == "write a test"
    assert output["limit"] == 4000


def test_cli_returns_retryable_status_when_llm_runtime_is_unavailable(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO('{"instruction":"write a test"}'))
    monkeypatch.setattr(
        cli, "execute_assistance",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ProgrammingLLMRuntimeError("LLM Runtime is unavailable.", retryable=True)
        ),
    )
    assert cli.main([]) == 75
    output = json.loads(capsys.readouterr().out)
    assert output["error"]["retryable"] is True
    assert output["error"]["type"] == "LLMRuntimeUnavailable"


def test_cli_rejects_non_object_json_without_calling_assistance(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO('["not","an","object"]'))
    monkeypatch.setattr(
        cli, "execute_assistance",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("must not run")),
    )
    assert cli.main([]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["type"] == "InvalidInput"
