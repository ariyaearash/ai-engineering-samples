# model_fallback

Tries several model providers in order and treats each kind of failure differently.

## Why

My video pipeline once stopped for a week. A backup provider was in place, but the prompt was too long for it, so the backup almost always failed. Retrying was no help, because the same prompt could never fit.

## How it works

```mermaid
flowchart TD
    A[Next provider] --> B{Paid, and paid is off?}
    B -- yes --> A
    B -- no --> C[Build a prompt for its limit]
    C -- "still too long" --> A
    C -- fits --> D[Call the model]
    D -- "valid answer" --> OK[Return the answer]
    D -- "413 too large, long rate limit, or no attempts left" --> A
    D -- "short rate limit" --> W[Wait as long as it asks]
    D -- "5xx, network or timeout" --> K[Wait a little longer each time]
    D -- "wrong shape" --> D
    W --> D
    K --> D
    A -- "no providers left" --> X[Raise, with the full history]
```

- Each provider gets a prompt built for its own limit. The newest history stays, the oldest goes first, and the instructions are never cut.
- Every call has a time limit, so a provider that hangs cannot block the next one.
- A rate limit longer than `max_wait` is not worth waiting for. The next provider is tried at once.
- Paid providers are off unless you turn them on, so an outage cannot start spending money.
- Every failure is written to `history`, so one log line explains the whole run.
- An unknown error is raised, not hidden. A bug should not look like an outage.

## Limits

- The token count is an estimate of four characters per token. Leave some room below the real limit, and more for languages other than English.
- There is a time limit for each call, not for the whole run.

## Try it

```bash
python -m model_fallback.demo
```

Code: [ladder.py](ladder.py), [prompt.py](prompt.py), [errors.py](errors.py). Tests: [test_model_fallback.py](../tests/test_model_fallback.py).
