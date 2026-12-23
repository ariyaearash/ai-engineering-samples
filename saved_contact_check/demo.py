"""Run with: python -m saved_contact_check.demo (offline, no API key)."""

from .check import Call, Contact, Turn, ensure_contact_saved


def fake_model(transcript: list[Turn]) -> Contact:
    """Stands in for the model call. It misheard one digit."""
    return Contact(name="Sam", phone="760-555-0118", note="Wants a call back on Monday.")


def main() -> None:
    call = Call(
        transcript=[
            Turn("caller", "I'm Sam, my number is 760 555 0188. Call me on Monday."),
            Turn("assistant", "Thank you Sam, I've saved your number."),
        ],
        caller_id="+17605550188",
    )
    print("Saved by the assistant's tool:", call.contact)
    print("Recovered after the call:     ", ensure_contact_saved(call, fake_model))
    print("What the owner receives:      ", call.contact)


if __name__ == "__main__":
    main()
