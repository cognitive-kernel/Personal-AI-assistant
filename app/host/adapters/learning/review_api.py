"""Host composition adapter exposing Learning's reviewer contract."""
from app import db, learning_review_adapters, ollama
from app.task_routes import require_loopback_client
from app.modules.learning.api.review_routes import create_review_router

router = create_review_router(
    review_adapters=learning_review_adapters,
    get_settings=db.get_settings,
    list_models=ollama.list_models,
    require_client=require_loopback_client,
)

__all__ = ["router"]
