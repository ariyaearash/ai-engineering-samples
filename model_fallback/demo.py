"""Run with: python -m model_fallback.demo (offline, no API key)."""

import asyncio

from pydantic import BaseModel

from .errors import RateLimited, Unavailable
from .ladder import FallbackLadder, Provider
from .prompt import estimate_tokens, fit_history


class Idea(BaseModel):
    title: str


async def busy(prompt: str) -> str:
    raise Unavailable("503")


def limited_once():
    calls = 0

    async def call(prompt: str) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RateLimited(retry_after=11)
        return f'{{"title": "Answered a prompt of {estimate_tokens(prompt)} tokens"}}'

    return call


async def pretend_to_sleep(seconds: float) -> None:
    print(f"(would wait {seconds:g}s)")


async def main() -> None:
    past_titles = [f"Past title number {n}" for n in range(500)]
    ladder = FallbackLadder(
        [
            Provider("first-free", busy),
            Provider("second-free", limited_once(), max_prompt_tokens=600),
            Provider("paid", busy, paid=True),
        ],
        sleep=pretend_to_sleep,
    )
    answer = await ladder.ask(
        lambda limit: fit_history("Suggest one new title. Avoid these:", past_titles, limit), Idea
    )
    print("Answered by:", answer.provider)
    print("Answer:     ", answer.value.title)
    print("History:")
    for line in answer.history:
        print("  -", line)


if __name__ == "__main__":
    asyncio.run(main())
