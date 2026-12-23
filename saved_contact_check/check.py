from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Turn:
    role: Literal["caller", "assistant"]
    text: str


@dataclass(frozen=True)
class Contact:
    name: str = ""
    phone: str = ""
    note: str = ""


@dataclass
class Call:
    transcript: list[Turn]
    caller_id: str = ""
    # Set by the assistant's save_contact tool. None means the tool never ran.
    contact: Contact | None = None
    recovered: bool = field(default=False, init=False)


# In production this is one small model call. It is passed in as a function, so
# the logic below can be tested without a network or an API key. Its prompt asks
# for one callback number in digits, and the code below does not trust that.
Extractor = Callable[[list[Turn]], Contact]

# Broad on purpose. A false match costs one small model call. A missed one can
# lose a customer.
_CLAIMS = re.compile(
    r"\b(?:i(?:'ve| have)?|we(?:'ve| have)?)\s+(?:(?:just|already)\s+)?"
    r"(?:saved|noted|recorded|written down|taken down)\b"
    r"|یادداشت کردم|ثبت کردم|ثبت شد",
    re.IGNORECASE,
)
_EXTENSION = re.compile(r"\s*(?:extension|ext\.?|x|#)\s*\d+\s*$", re.IGNORECASE)
# A blocked caller ID arrives as a word such as "anonymous".
_CALLER_ID = re.compile(r"\+?\d{8,15}")


def claims_saved(transcript: list[Turn]) -> bool:
    """True if the assistant told the caller that their details were saved."""
    return any(
        turn.role == "assistant" and _CLAIMS.search(turn.text.replace("\u2019", "'"))
        for turn in transcript
    )


def phone_digits(phone: str) -> str:
    """The ten digits of one US or Canadian number, or "" if it is not exactly one.

    Drops +1 and an extension, and reads Persian and Arabic digits as 0 to 9.
    """
    number = _EXTENSION.sub("", phone)
    digits = "".join(str(int(char)) for char in number if char.isdecimal())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if len(digits) == 10 else ""


def ensure_contact_saved(call: Call, extract: Extractor, business_phone: str = "") -> bool:
    """Make the assistant's promise true after the call. Returns True if it had to.

    Does nothing when the tool ran, or when nothing was promised, so a normal
    call costs no extra model request.
    """
    if call.contact is not None or not claims_saved(call.transcript):
        return False

    try:
        found = extract(call.transcript)
    except Exception:  # any provider error: the caller ID below still works
        log.exception("contact extraction failed")
        found = Contact()

    spoken = found.phone
    caller_id = call.caller_id if _CALLER_ID.fullmatch(call.caller_id) else ""
    ours = phone_digits(business_phone)
    if ours:
        # The model can pick up our own number from the greeting, and a
        # forwarded call can show it as the caller ID.
        spoken = "" if phone_digits(spoken) == ours else spoken
        caller_id = "" if phone_digits(caller_id) == ours else caller_id

    phone, warning = _choose_phone(spoken, caller_id)
    if not (phone or found.name or warning):
        return False

    note = " ".join(part for part in (found.note, warning) if part)
    call.contact = Contact(name=found.name, phone=phone, note=note)
    call.recovered = True
    return True


def _choose_phone(spoken: str, caller_id: str) -> tuple[str, str]:
    """Prefer the number the caller asked for, but never hide a mismatch.

    Speech recognition can drop or double a digit. The caller ID comes from the
    phone network, so it goes next to the spoken number when the two differ.
    """
    said = phone_digits(spoken)
    if not said:
        # Half a number, or two at once: useless to dial, but worth reading.
        return caller_id, f"[Could not read one full number in: {spoken}]" if spoken else ""
    if caller_id and said != phone_digits(caller_id):
        return spoken, f"[Caller ID is different: {caller_id}]"
    return spoken, ""
