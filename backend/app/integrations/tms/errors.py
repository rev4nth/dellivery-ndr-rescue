class TmsError(Exception):
    """Base class. `code` is the TMS error code when one was returned."""

    def __init__(self, message: str, code: str = "", status: int | None = None) -> None:
        self.code = code
        self.status = status
        super().__init__(message)


class TmsRejected(TmsError):
    """A definite 4xx answer. The operation did not happen and must not be retried as is."""


class TmsUnavailable(TmsError):
    """5xx, timeout, dropped connection or rate limit. For a write the outcome is unknown."""
