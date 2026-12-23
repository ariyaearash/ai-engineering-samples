"""Run with: python -m scope_not_price.demo (offline, no API key)."""

from decimal import Decimal

from .models import CatalogItem, Scope
from .pricing import price_scope

# Invented shop, invented prices.
CATALOG = [
    CatalogItem(
        code="BRAKE-PAD",
        description="Replace brake pads",
        unit="wheel",
        material=Decimal("12.50"),
        labor=Decimal("18.00"),
    ),
    CatalogItem(
        code="CABLE",
        description="Replace shift cable",
        unit="foot",
        material=Decimal("1.20"),
        labor=Decimal("3.00"),
        waste=Decimal("0.10"),
    ),
]

# What a model might answer. One code does not exist, and one note names a price.
MODEL_ANSWER = """
{
  "lines": [
    {"code": "BRAKE-PAD", "quantity": 2, "reason": "Both pads look worn."},
    {"code": "CABLE", "quantity": 6, "reason": "The cable is frayed."},
    {"code": "FRAME-POLISH", "quantity": 1, "reason": "The frame is dull."}
  ],
  "notes": ["The rear wheel was not visible. A new wheel could add $300."]
}
"""


def main() -> None:
    quote = price_scope(Scope.model_validate_json(MODEL_ANSWER), CATALOG)
    for line in quote.lines:
        print(f"{line.description:<22} {line.quantity} {line.unit:<6} {line.total:>8}")
    print(f"{'Total':<34} {quote.total:>8}")
    print("Status:         ", quote.status)
    print("Customer notes: ", quote.notes)
    print("Review reasons: ", quote.review_reasons)
    print("Removed:        ", quote.removed_sentences)


if __name__ == "__main__":
    main()
