from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from .models import CatalogItem, PricedLine, Quote, Scope

CENT = Decimal("0.01")
DEFAULT_REVIEW_ABOVE = Decimal("1500")

_MONEY = re.compile(
    r"\$\s*\.?\d"  # $300, $.99
    r"|\d\s*\$"  # 300$
    r"|\busd\b"  # 300 USD
    r"|\b(?:dollars?|bucks)\b",  # three hundred dollars
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def remove_money_sentences(text: str) -> tuple[str, list[str]]:
    """Drop every sentence that names an amount. Returns (kept text, removed sentences).

    The prompt can tell the model not to write prices, but a sentence like
    "this could add $300" still looks like a real quote to a customer.
    """
    kept: list[str] = []
    removed: list[str] = []
    for sentence in _SENTENCE_END.split(text.strip()):
        if sentence:
            (removed if _MONEY.search(sentence) else kept).append(sentence)
    return " ".join(kept), removed


def price_scope(
    scope: Scope,
    catalog: Iterable[CatalogItem],
    review_above: Decimal = DEFAULT_REVIEW_ABOVE,
) -> Quote:
    """Price a model-written scope from the catalog, and only from the catalog."""
    by_code = {item.code: item for item in catalog}
    lines: list[PricedLine] = []
    review: list[str] = []
    removed: list[str] = []

    for line in scope.lines:
        item = by_code.get(line.code)
        if item is None:
            # The model invented a code. Never guess a price for it.
            review.append(f"unknown code: {line.code}")
            continue
        material = line.quantity * item.material * (1 + item.waste)
        labor = line.quantity * item.labor
        reason, taken = remove_money_sentences(line.reason)
        removed += taken
        lines.append(
            PricedLine(
                code=item.code,
                description=item.description,
                quantity=line.quantity,
                unit=item.unit,
                total=(material + labor).quantize(CENT, ROUND_HALF_UP),
                reason=reason,
            )
        )

    notes: list[str] = []
    for note in scope.notes:
        clean, taken = remove_money_sentences(note)
        removed += taken
        if clean:
            notes.append(clean)

    # Add the rounded lines, so the total always matches what the customer sees.
    total = sum((line.total for line in lines), Decimal("0.00"))
    if not lines:
        review.append("nothing could be priced")
    if total > review_above:
        review.append(f"total {total} is above the review limit {review_above}")

    return Quote(
        status="needs_review" if review else "ready",
        lines=lines,
        notes=notes,
        total=total,
        review_reasons=review,
        removed_sentences=removed,
    )
