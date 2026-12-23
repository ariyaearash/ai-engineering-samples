# saved_contact_check

Catches a phone assistant that says "I've saved your number" when it did not.

## Why

The caller hangs up happy and the business gets nothing. Nobody sees an error, because nothing crashed. In my phone receptionist, changing the prompt did not fix it, so the check moved into code.

## How it works

```mermaid
flowchart TD
    A[Call ends] --> B{Did the save tool run?}
    B -- yes --> Z[Nothing to do]
    B -- no --> C{Did the assistant say it saved?}
    C -- no --> Z
    C -- yes --> D[One small model call: name and callback number]
    D --> F{One full number?}
    F -- "yes, same as the caller ID" --> S[Save the contact]
    F -- "yes, but different" --> G[Save it with the caller ID in a warning]
    F -- "no, or the call failed" --> E{Usable caller ID?}
    E -- yes --> H[Save the caller ID, with what was heard as a note]
    E -- no --> N[Save the name or note, if there is one]
```

- A normal call costs nothing extra. The model runs only when the save tool did not run and the assistant sounds like it promised.
- Speech recognition can drop or double a digit, so a number that differs from the caller ID is saved with a warning next to it.
- Half a number, or two numbers at once, is never saved as the number to call. It goes in the note.
- The business's own number is never saved as the caller's.
- Persian and Arabic digits are read the same way as 0 to 9.

## Limits

- It finds a promise by looking for known phrases, so a new way of saying "I saved it" has to be added. The phrases are broad on purpose: a false match costs one small model call, a missed one can lose a customer.
- Spoken numbers are checked as US and Canadian numbers. A caller ID from another country is kept as it is.
- Turning spoken words into digits, and choosing between two numbers, is the model's job. The code only refuses an answer that is not one full number.

## Try it

```bash
python -m saved_contact_check.demo
```

Code: [check.py](check.py). Tests: [test_saved_contact_check.py](../tests/test_saved_contact_check.py).
