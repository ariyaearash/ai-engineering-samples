from decimal import Decimal

import pytest
from pydantic import ValidationError

from scope_not_price import CatalogItem, Scope, price_scope, remove_money_sentences

CATALOG = [
    CatalogItem(
        code="PAD",
        description="Brake pads",
        unit="wheel",
        material=Decimal("12.50"),
        labor=Decimal("18.00"),
    ),
    CatalogItem(
        code="CABLE",
        description="Cable",
        unit="foot",
        material=Decimal("1.00"),
        labor=Decimal("2.00"),
        waste=Decimal("0.10"),
    ),
]


def scope(*lines, notes=()):
    return Scope.model_validate(
        {
            "lines": [{"code": c, "quantity": q, "reason": r} for c, q, r in lines],
            "notes": list(notes),
        }
    )


def test_total_comes_from_the_catalog():
    quote = price_scope(scope(("PAD", 2, "Worn.")), CATALOG)
    assert quote.total == Decimal("61.00")
    assert quote.status == "ready"


def test_waste_is_charged_on_material_only():
    quote = price_scope(scope(("CABLE", 10, "")), CATALOG)
    assert quote.total == Decimal("31.00")  # 10 * 1.00 * 1.10 + 10 * 2.00


def test_total_is_the_sum_of_the_rounded_lines():
    quote = price_scope(scope(("CABLE", 0.05, ""), ("CABLE", 0.05, "")), CATALOG)
    assert [line.total for line in quote.lines] == [Decimal("0.16"), Decimal("0.16")]
    assert quote.total == Decimal("0.32")  # rounding only the sum would give 0.31


def test_model_cannot_send_a_price():
    with pytest.raises(ValidationError):
        Scope.model_validate({"lines": [{"code": "PAD", "quantity": 1, "price": 9}]})


@pytest.mark.parametrize("quantity", [0, -1, 501, True, float("nan"), float("inf")])
def test_impossible_quantities_are_rejected(quantity):
    with pytest.raises(ValidationError):
        scope(("PAD", quantity, ""))


def test_a_catalog_with_a_negative_price_is_rejected():
    with pytest.raises(ValidationError):
        CatalogItem(code="X", description="", unit="each", material=Decimal("-1"), labor=0)


def test_invented_code_is_held_and_never_priced():
    quote = price_scope(scope(("PAD", 1, ""), ("GOLD", 1, "")), CATALOG)
    assert [line.code for line in quote.lines] == ["PAD"]
    assert quote.status == "needs_review"
    assert quote.review_reasons == ["unknown code: GOLD"]


def test_empty_scope_is_held():
    assert price_scope(scope(), CATALOG).status == "needs_review"


def test_review_limit_is_exclusive():
    at_limit = price_scope(scope(("PAD", 2, "")), CATALOG, review_above=Decimal("61.00"))
    over = price_scope(scope(("PAD", 2, "")), CATALOG, review_above=Decimal("60.99"))
    assert (at_limit.status, over.status) == ("ready", "needs_review")


@pytest.mark.parametrize(
    "sentence",
    [
        "It could add $300.",
        "It adds $.99.",
        "It adds $  300.",
        "Add 300$ more.",
        "About 300 USD.",
        "Three hundred dollars more.",
    ],
)
def test_sentences_with_money_are_removed(sentence):
    assert remove_money_sentences(f"The pad is worn. {sentence}") == (
        "The pad is worn.",
        [sentence],
    )


def test_sizes_are_not_money():
    text = "The cable is 6 feet long. Two wheels need pads."
    assert remove_money_sentences(text) == (text, [])


def test_removed_sentences_reach_the_owner_not_the_customer():
    quote = price_scope(
        scope(("PAD", 1, "Worn. Costs 40 dollars."), notes=["A new wheel is $300."]), CATALOG
    )
    assert quote.lines[0].reason == "Worn."
    assert quote.notes == []
    assert quote.removed_sentences == ["Costs 40 dollars.", "A new wheel is $300."]
