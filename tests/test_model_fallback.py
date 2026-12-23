import asyncio

import pytest
from pydantic import BaseModel, ValidationError

from model_fallback import (
    AllProvidersFailed,
    FallbackLadder,
    PromptTooLarge,
    Provider,
    RateLimited,
    Unavailable,
    estimate_tokens,
    fit_history,
)

GOOD = '{"title": "ok"}'


class Idea(BaseModel):
    title: str


class FakeModel:
    """Plays back a list of answers and errors, and remembers the prompts."""

    def __init__(self, *script):
        self.script = list(script)
        self.prompts = []

    async def __call__(self, prompt):
        self.prompts.append(prompt)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def ask(*providers, build=lambda limit: "prompt", **options):
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    ladder = FallbackLadder(providers, sleep=sleep, **options)
    return asyncio.run(ladder.ask(build, Idea)), waits


def test_first_provider_answers():
    second = FakeModel()
    answer, waits = ask(Provider("a", FakeModel(GOOD)), Provider("b", second))
    assert (answer.value.title, answer.provider, answer.history) == ("ok", "a", [])
    assert waits == [] and second.prompts == []


def test_too_large_moves_on_at_once():
    first = FakeModel(PromptTooLarge())
    answer, waits = ask(Provider("a", first), Provider("b", FakeModel(GOOD)))
    assert answer.provider == "b"
    assert len(first.prompts) == 1 and waits == []


def test_rate_limit_waits_as_long_as_the_provider_asks():
    answer, waits = ask(Provider("a", FakeModel(RateLimited(11), GOOD)))
    assert answer.provider == "a" and waits == [11]


def test_a_very_long_rate_limit_moves_on_at_once():
    first = FakeModel(RateLimited(3600))
    answer, waits = ask(Provider("a", first), Provider("b", FakeModel(GOOD)), max_wait=65)
    assert answer.provider == "b"
    assert len(first.prompts) == 1 and waits == []


def test_a_provider_that_never_answers_is_given_up():
    async def stalled(prompt):
        await asyncio.Event().wait()

    answer, _ = ask(
        Provider("a", stalled), Provider("b", FakeModel(GOOD)), timeout=0.01, attempts=1
    )
    assert answer.provider == "b" and answer.history == ["a: unavailable (timed out)"]


def test_unavailable_backs_off_then_moves_on_without_a_last_wait():
    first = FakeModel(Unavailable("503"), Unavailable("503"), Unavailable("503"))
    answer, waits = ask(Provider("a", first), Provider("b", FakeModel(GOOD)), backoff=2)
    assert answer.provider == "b" and waits == [2, 4]


@pytest.mark.parametrize("bad", ["not json", '{"name": "wrong field"}'])
def test_invalid_answers_are_asked_again(bad):
    answer, waits = ask(Provider("a", FakeModel(bad, GOOD)))
    assert answer.value.title == "ok" and waits == []


def test_paid_provider_is_never_called_by_default():
    paid = FakeModel(GOOD)
    with pytest.raises(AllProvidersFailed) as failure:
        ask(Provider("free", FakeModel(PromptTooLarge())), Provider("paid", paid, paid=True))
    assert paid.prompts == []
    assert failure.value.history == [
        "free: prompt too large",
        "paid: skipped, paid providers are off",
    ]


def test_paid_provider_answers_when_allowed():
    answer, _ = ask(Provider("paid", FakeModel(GOOD), paid=True), allow_paid=True)
    assert answer.provider == "paid"


def test_each_provider_gets_a_prompt_that_fits():
    small = FakeModel(PromptTooLarge())
    large = FakeModel(GOOD)
    history = [f"line {n}" for n in range(200)]
    ask(
        Provider("small", small, max_prompt_tokens=50),
        Provider("large", large),
        build=lambda limit: fit_history("Instructions", history, limit),
    )
    assert estimate_tokens(small.prompts[0]) <= 50
    assert small.prompts[0].startswith("Instructions") and small.prompts[0].endswith("line 199")
    assert "line 0\n" in large.prompts[0]


def test_provider_is_skipped_when_the_instructions_alone_do_not_fit():
    small = FakeModel()
    answer, _ = ask(
        Provider("small", small, max_prompt_tokens=2),
        Provider("large", FakeModel(GOOD)),
        build=lambda limit: fit_history("Very long instructions", [], limit),
    )
    assert answer.provider == "large" and small.prompts == []


def test_unknown_errors_are_not_hidden():
    with pytest.raises(KeyError):
        ask(Provider("a", FakeModel(KeyError("bug"))), Provider("b", FakeModel(GOOD)))


def test_a_validation_error_inside_a_provider_is_a_bug_not_a_bad_answer():
    async def broken(prompt):
        Idea.model_validate({})

    with pytest.raises(ValidationError):
        ask(Provider("a", broken), Provider("b", FakeModel(GOOD)))


def test_attempts_must_be_positive():
    with pytest.raises(ValueError):
        FallbackLadder([], attempts=0)
