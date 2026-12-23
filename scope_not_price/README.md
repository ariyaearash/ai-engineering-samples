# scope_not_price

The model decides **what** work a job needs. Python decides **what it costs**.

## Why

Ask a model for a quote and it will give you a number that looks right. Sometimes it is made up. A customer cannot tell the difference, so the model never gets to write a price here.

## How it works

```mermaid
flowchart TD
    A[Model answer as JSON] --> B{Matches the schema?}
    B -- "no: extra price field, impossible quantity" --> X[Rejected]
    B -- yes --> C{"Each line: code in the catalog?"}
    C -- yes --> D[Price it from the catalog]
    C -- no --> F[Leave it out and note why]
    D --> E[Remove sentences that name an amount]
    F --> E
    E --> G{"Unknown code, nothing priced, or total over the limit?"}
    G -- yes --> P[Needs review]
    G -- no --> Q[Ready]
```

- The schema has no price field, and an extra field is an error.
- A code that is not in the catalog is never priced. The quote waits for a person.
- Money uses `Decimal`, and the total is the sum of the rounded lines, so it always matches what the customer sees.
- A sentence such as "this could add $300" is removed from the customer's text and kept for the owner.

## Limits

- The money filter only knows common ways to write dollar amounts in English. "Three grand" gets through.
- The quantity limit is per line. The review limit on the total is what catches many large lines.
- `review_reasons` and `removed_sentences` are for the owner. Do not send the whole `Quote` to a customer.

## Try it

```bash
python -m scope_not_price.demo
```

Code: [models.py](models.py), [pricing.py](pricing.py). Tests: [test_scope_not_price.py](../tests/test_scope_not_price.py).
