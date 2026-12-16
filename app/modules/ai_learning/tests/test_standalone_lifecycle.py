import asyncio

from ai_learning.api import app as ai_learning_app


def test_standalone_asgi_lifespan_uses_module_owned_lifecycle(monkeypatch):
    calls = []
    monkeypatch.setattr(ai_learning_app, "initialize_store", lambda: calls.append("initialize"))
    monkeypatch.setattr(ai_learning_app, "start_maintenance", lambda: calls.append("start"))
    monkeypatch.setattr(ai_learning_app, "stop_maintenance", lambda: calls.append("stop") or True)
    app = ai_learning_app.create_app()

    async def exercise_lifespan():
        async with app.router.lifespan_context(app):
            assert calls == ["initialize", "start"]

    asyncio.run(exercise_lifespan())

    assert calls == ["initialize", "start", "stop"]
