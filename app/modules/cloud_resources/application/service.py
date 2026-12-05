"""Portable Cloud Resources application service with explicit external ports."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Callable

from ..domain import candidate_extraction
from ..infrastructure import repository
from ..domain.errors import CloudResourceError


class CloudResourcesService:
    """Domain service for candidate lifecycle and dry-run plans.

    Discovery scheduling and optional URL canonicalization are supplied by the
    embedding application; all candidate and plan persistence stays module-owned.
    """

    def __init__(
        self,
        *,
        enqueue_discovery_task: Callable[..., dict[str, Any]],
        source_identity: Callable[[str], str] | None = None,
    ) -> None:
        if not callable(enqueue_discovery_task):
            raise TypeError("enqueue_discovery_task must be callable.")
        if source_identity is not None and not callable(source_identity):
            raise TypeError("source_identity must be callable or None.")
        self._enqueue_discovery_task = enqueue_discovery_task
        self._source_identity = source_identity

    def latest_discovery_run(self) -> dict[str, Any] | None:
        return repository.latest_discovery_run()

    def list_candidates(self, *, limit: int = 100) -> list[dict[str, Any]]:
        return repository.list_candidates(
            limit=limit, source_identity=self._source_identity
        )

    def enqueue_discovery_task(self, *, manual: bool = False) -> dict[str, Any]:
        if type(manual) is not bool:
            raise ValueError("manual must be a boolean.")
        return self._enqueue_discovery_task(manual=manual)

    def list_resource_selection_plans(self, *, limit: int = 20) -> list[dict[str, Any]]:
        return repository.list_resource_selection_plans(limit=limit)

    def get_resource_selection_plan(self, plan_id: int) -> dict[str, Any]:
        return repository.get_resource_selection_plan(plan_id)

    def save_resource_selection_plan(self, plan: Any) -> dict[str, Any]:
        return repository.save_resource_selection_plan(plan)

    def add_manual_candidate(
        self, *, source_url: str, title: str, description: str
    ) -> dict[str, Any]:
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 300:
            raise CloudResourceError("Title must contain 1 to 300 characters.")
        if (
            not isinstance(description, str)
            or not description.strip()
            or len(description.strip()) > 4000
        ):
            raise CloudResourceError("Description must contain 1 to 4000 characters.")
        document = SimpleNamespace(
            url=source_url.strip(),
            title=" ".join(title.split()),
            text=" ".join(description.split()),
        )
        candidate = candidate_extraction.candidate_record(
            document, "manual_user_entry"
        )
        if candidate is None:
            raise CloudResourceError(
                "The title and description must contain specific cloud-compute and offer evidence."
            )
        return repository.add_manual_candidate(candidate)

    def delete_candidate(self, candidate_id: int) -> dict[str, Any]:
        return repository.delete_candidate(candidate_id)

    def review_candidate(
        self,
        candidate_id: int,
        *,
        expected_content_sha256: str,
        review_status: str,
        availability_status: str = "unknown",
        quota: dict[str, Any] | None = None,
        terms_url: str | None = None,
    ) -> dict[str, Any]:
        return repository.review_candidate(
            candidate_id,
            expected_content_sha256=expected_content_sha256,
            review_status=review_status,
            availability_status=availability_status,
            quota=quota,
            terms_url=terms_url,
        )

    def review_claim(
        self,
        candidate_id: int,
        claim_id: int,
        *,
        expected_source_content_sha256: str,
        review_status: str,
    ) -> dict[str, Any]:
        return repository.review_claim(
            candidate_id,
            claim_id,
            expected_source_content_sha256=expected_source_content_sha256,
            review_status=review_status,
        )


__all__ = ["CloudResourcesService"]
