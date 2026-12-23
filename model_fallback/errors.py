from __future__ import annotations


class PromptTooLarge(Exception):
    """HTTP 413. Sending the same prompt again can never work."""


class RateLimited(Exception):
    """HTTP 429. Works again after a wait."""

    def __init__(self, retry_after: float = 20.0) -> None:
        super().__init__(f"rate limited, retry after {retry_after:g}s")
        self.retry_after = retry_after


class Unavailable(Exception):
    """HTTP 5xx or a network error. May work again soon."""


class AllProvidersFailed(Exception):
    """Carries one line per failed step, so the log explains the whole failure."""

    def __init__(self, history: list[str]) -> None:
        super().__init__("no provider answered: " + "; ".join(history))
        self.history = history
