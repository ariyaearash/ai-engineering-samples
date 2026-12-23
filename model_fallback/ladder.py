from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from .errors import AllProvidersFailed, PromptTooLarge, RateLimited, Unavailable
from .prompt import estimate_tokens

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class Provider:
    name: str
    # Sends a prompt, returns the raw JSON text, raises the errors in errors.py.
    call: Callable[[str], Awaitable[str]]
    max_prompt_tokens: int | None = None
    paid: bool = False


@dataclass(frozen=True)
class Answer(Generic[T]):
    value: T
    provider: str
    history: list[str]


class FallbackLadder:
    def __init__(
        self,
        providers: Sequence[Provider],
        *,
        allow_paid: bool = False,
        attempts: int = 3,
        backoff: float = 2.0,
        max_wait: float = 65.0,
        timeout: float = 60.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if attempts < 1:
            raise ValueError("attempts must be at least 1")
        self.providers = providers
        self.allow_paid = allow_paid
        self.attempts = attempts
        self.backoff = backoff
        self.max_wait = max_wait  # longest rate-limit wait worth taking, in seconds
        self.timeout = timeout  # longest single call, in seconds
        self.sleep = sleep

    async def ask(
        self, build_prompt: Callable[[int | None], str], output_type: type[T]
    ) -> Answer[T]:
        """Return the first valid answer.

        `build_prompt` receives each provider's token limit, so a provider with
        a small limit gets a shorter prompt instead of a certain rejection.
        """
        history: list[str] = []
        for provider in self.providers:
            if provider.paid and not self.allow_paid:
                # An outage of the free providers must not start spending money.
                history.append(f"{provider.name}: skipped, paid providers are off")
                continue
            prompt = build_prompt(provider.max_prompt_tokens)
            limit = provider.max_prompt_tokens
            if limit is not None and estimate_tokens(prompt) > limit:
                history.append(f"{provider.name}: skipped, prompt is over its limit")
                continue
            value = await self._ask_one(provider, prompt, output_type, history)
            if value is not None:
                return Answer(value=value, provider=provider.name, history=history)
        raise AllProvidersFailed(history)

    async def _ask_one(
        self, provider: Provider, prompt: str, output_type: type[T], history: list[str]
    ) -> T | None:
        for attempt in range(1, self.attempts + 1):
            wait = 0.0
            try:
                async with asyncio.timeout(self.timeout):
                    raw = await provider.call(prompt)
            except PromptTooLarge:
                history.append(f"{provider.name}: prompt too large")
                return None
            except RateLimited as error:
                history.append(f"{provider.name}: {error}")
                if error.retry_after > self.max_wait:
                    return None  # the next provider can answer sooner
                wait = error.retry_after
            except (Unavailable, TimeoutError) as error:
                history.append(f"{provider.name}: unavailable ({str(error) or 'timed out'})")
                wait = self.backoff * 2 ** (attempt - 1)
            else:
                try:
                    return output_type.model_validate_json(raw)
                except ValidationError as error:
                    # Bad JSON or a missing field. Asking again needs no wait.
                    count = error.error_count()
                    history.append(f"{provider.name}: invalid answer ({count} errors)")
            if wait and attempt < self.attempts:
                await self.sleep(wait)
        return None
