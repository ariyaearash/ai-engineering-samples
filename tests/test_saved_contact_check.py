import pytest

from saved_contact_check import (
    Call,
    Contact,
    Turn,
    claims_saved,
    ensure_contact_saved,
    phone_digits,
)

CALLER_ID = "+17605550188"
PROMISE = Turn("assistant", "Thanks, I've saved your number.")


def extractor(**fields):
    return lambda transcript: Contact(**fields)


class CountingExtractor:
    """Counts its calls, because an exception here would be caught by the code under test."""

    calls = 0

    def __call__(self, transcript):
        self.calls += 1
        return Contact(name="Unexpected")


def test_nothing_happens_when_the_tool_ran():
    saved = Contact(name="Sam", phone="7605550188")
    call = Call([PROMISE], CALLER_ID, contact=saved)
    model = CountingExtractor()
    assert ensure_contact_saved(call, model) is False
    assert call.contact is saved and model.calls == 0


def test_nothing_happens_when_nothing_was_promised():
    call = Call([Turn("assistant", "We open at nine.")], CALLER_ID)
    model = CountingExtractor()
    assert ensure_contact_saved(call, model) is False
    assert call.contact is None and model.calls == 0


def test_the_callers_own_words_are_not_a_promise():
    assert not claims_saved([Turn("caller", "I saved your number last week.")])


@pytest.mark.parametrize(
    "text",
    [
        "I have noted that.",
        "I have already saved your number.",
        "I\u2019ve written down your number.",
        "شماره‌تان را یادداشت کردم.",
    ],
)
def test_promises_are_found_in_both_languages(text):
    assert claims_saved([Turn("assistant", text)])


def test_a_broken_promise_is_repaired():
    call = Call([PROMISE], CALLER_ID)
    assert ensure_contact_saved(call, extractor(name="Sam", phone="(760) 555-0188"))
    assert call.contact == Contact(name="Sam", phone="(760) 555-0188")
    assert call.recovered


def test_a_misheard_digit_is_shown_next_to_the_caller_id():
    call = Call([PROMISE], CALLER_ID)
    ensure_contact_saved(call, extractor(phone="760-555-0118"))
    assert call.contact.phone == "760-555-0118"
    assert CALLER_ID in call.contact.note


UNREADABLE = ["555-0188", "760-555-0188 and 858-555-0101"]


@pytest.mark.parametrize("heard", UNREADABLE)
def test_an_unreadable_number_is_replaced_by_the_caller_id(heard):
    call = Call([PROMISE], CALLER_ID)
    ensure_contact_saved(call, extractor(phone=heard))
    assert call.contact.phone == CALLER_ID
    assert heard in call.contact.note


@pytest.mark.parametrize("heard", UNREADABLE)
def test_an_unreadable_number_stays_in_the_note_when_there_is_no_caller_id(heard):
    call = Call([PROMISE], caller_id="anonymous")
    assert ensure_contact_saved(call, extractor(phone=heard))
    assert call.contact.phone == "" and heard in call.contact.note


def test_an_extension_is_kept_and_is_not_a_mismatch():
    call = Call([PROMISE], CALLER_ID)
    ensure_contact_saved(call, extractor(phone="(760) 555-0188 ext. 7"))
    assert call.contact == Contact(phone="(760) 555-0188 ext. 7")


def test_a_caller_id_from_another_country_is_kept():
    call = Call([PROMISE], caller_id="+442079460018")
    ensure_contact_saved(call, extractor())
    assert call.contact.phone == "+442079460018"


def test_caller_id_is_used_when_the_model_call_fails():
    def broken(transcript):
        raise TimeoutError

    call = Call([PROMISE], CALLER_ID)
    assert ensure_contact_saved(call, broken)
    assert call.contact.phone == CALLER_ID


def test_our_own_number_is_never_saved_as_the_callers():
    call = Call([PROMISE], CALLER_ID)
    ensure_contact_saved(call, extractor(phone="858-555-0100"), business_phone="+18585550100")
    assert call.contact.phone == CALLER_ID


def test_our_own_number_is_ignored_as_a_caller_id_too():
    call = Call([PROMISE], caller_id="+18585550100")
    assert ensure_contact_saved(call, extractor(), business_phone="+18585550100") is False
    assert call.contact is None


def test_no_number_and_no_name_is_not_reported_as_a_contact():
    call = Call([PROMISE], caller_id="")
    assert ensure_contact_saved(call, extractor()) is False
    assert call.contact is None


@pytest.mark.parametrize("blocked", ["anonymous", "Anonymous (privacy=1)"])
def test_a_blocked_caller_id_is_not_saved_as_a_number(blocked):
    call = Call([PROMISE], caller_id=blocked)
    assert ensure_contact_saved(call, extractor(name="Sam"))
    assert call.contact == Contact(name="Sam", phone="")


@pytest.mark.parametrize(
    "written", ["+1 (760) 555-0188", "760.555.0188 x12", "۷۶۰۵۵۵۰۱۸۸", "٧٦٠٥٥٥٠١٨٨"]
)
def test_digits_are_normalized(written):
    assert phone_digits(written) == "7605550188"
