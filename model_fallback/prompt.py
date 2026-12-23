from __future__ import annotations

from collections.abc import Sequence


def estimate_tokens(text: str) -> int:
    """Rough count, about four characters per token, rounded up."""
    return -(-len(text) // 4)


def fit_history(base: str, history: Sequence[str], max_tokens: int | None) -> str:
    """Add as many of the newest history lines as the provider can take.

    `history` is ordered oldest to newest. It stops at the first line that does
    not fit, so the history has no gaps. The instructions in `base` are never cut:
    if they alone are too long, the ladder skips that provider.
    """
    kept: list[str] = []
    for line in reversed(history):
        candidate = "\n".join([base, line, *kept])
        if max_tokens is not None and estimate_tokens(candidate) > max_tokens:
            break
        kept.insert(0, line)
    return "\n".join([base, *kept])
