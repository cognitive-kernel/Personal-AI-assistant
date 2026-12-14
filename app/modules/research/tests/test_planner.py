import json

import pytest

from research import planner


def _steps():
    return [
        {
            "question": "Which official documentation defines the feature?",
            "source_focus": "Official documentation",
            "acceptance_criteria": "Identify a primary URL and version scope.",
        },
        {
            "question": "What behavior and limitations are documented?",
            "source_focus": "API reference and release notes",
            "acceptance_criteria": "Separate supported behavior from limitations.",
        },
    ]


def test_plan_validation_is_bounded_and_rejects_duplicate_questions():
    assert planner.validate_plan({"steps": _steps()}, max_steps=3) == _steps()
    with pytest.raises(ValueError, match="duplicate"):
        duplicate = _steps()
        duplicate[1]["question"] = duplicate[0]["question"]
        planner.validate_plan({"steps": duplicate}, max_steps=3)


def test_plan_response_parser_accepts_json_envelope_and_rejects_invalid_json():
    payload = json.dumps({"steps": _steps()})
    assert planner.parse_plan_response("prefix " + payload + " suffix", max_steps=3) == _steps()
    with pytest.raises(ValueError, match="valid JSON"):
        planner.parse_plan_response("not json", max_steps=3)


def test_build_plan_uses_injected_chat_port_without_host_imports():
    captured = {}

    def fake_chat(message, **kwargs):
        captured["message"] = json.loads(message)
        captured["kwargs"] = kwargs
        return json.dumps({"steps": _steps()})

    assert planner.build_plan("Compare two documented features", chat=fake_chat, max_steps=3) == _steps()
    assert captured["kwargs"]["purpose"] == "research_plan"
    assert captured["message"]["max_steps"] == 3
    assert "Do not execute code" in captured["message"]["instruction"]
