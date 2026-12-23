# AI engineering samples

[![tests](https://github.com/ariyaearash/ai-engineering-samples/actions/workflows/tests.yml/badge.svg)](https://github.com/ariyaearash/ai-engineering-samples/actions/workflows/tests.yml)

Three small Python samples of how I keep LLM products reliable. Each one comes from a problem I met in a product I run. The product code is private, so these are clean rewrites with invented data.

| Sample | The problem | The answer | Used in |
|---|---|---|---|
| [scope_not_price](scope_not_price) | A model that writes prices will sometimes invent one | The model picks work items, plain code does the money | [HowMuch](https://askhowmuch.com), a remodeling cost estimator |
| [saved_contact_check](saved_contact_check) | A phone assistant says "I saved your number" and did not | Check the claim after the call and repair it | An English and Farsi phone receptionist |
| [model_fallback](model_fallback) | One model provider goes down and the whole job stops | A ladder of providers, with a rule for each kind of failure | A video pipeline for five YouTube channels |

## The idea they share

The model does the part that needs judgment. Ordinary code checks the result and makes every decision that must be right.

```mermaid
flowchart LR
    U[User input] --> M[Model]
    M --> C[Plain code checks the answer]
    C -- fine --> O[Use it]
    C -- not fine --> F[A fixed rule: reject, repair, retry or hold for a person]
```

Each sample has its own diagram with the exact rules.

## Run it

Needs Python 3.11 or newer. Once installed, the tests and demos run offline with no API key: the model call is passed in as a function, so they use a fake one.

```bash
git clone https://github.com/ariyaearash/ai-engineering-samples.git
cd ai-engineering-samples
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m scope_not_price.demo
python -m saved_contact_check.demo
python -m model_fallback.demo
```

GitHub also runs the tests on every push to `main` and every pull request, on Python 3.11 and 3.13.

## About

I'm Arash Ghasemabadi, an AI engineer in Los Angeles. I work with AI coding agents (Claude Code) every day, and I used them here too.

[LinkedIn](https://www.linkedin.com/in/arash-ghasemabadi-271b5a361) · [GitHub](https://github.com/ariyaearash)
