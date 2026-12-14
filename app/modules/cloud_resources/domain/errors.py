"""Public domain errors for Cloud Resources persistence and workflows."""


class CloudResourceError(RuntimeError):
    """Raised when cloud-resource discovery storage or input is invalid."""


class CloudResourceNotFoundError(CloudResourceError):
    """Raised when a review targets a missing candidate."""


class CloudResourceConflictError(CloudResourceError):
    """Raised when evidence changed or is too stale to review safely."""
