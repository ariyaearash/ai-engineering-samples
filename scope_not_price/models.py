from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScopeLine(BaseModel):
    """One piece of work the model asks for. There is no price field on purpose."""

    # "forbid" turns an extra key such as "price" into a validation error
    # instead of quietly dropping it.
    model_config = ConfigDict(extra="forbid")

    code: str
    quantity: Decimal = Field(gt=0, le=500)
    reason: str = ""


class Scope(BaseModel):
    """Everything the model is allowed to decide."""

    model_config = ConfigDict(extra="forbid")

    lines: list[ScopeLine]
    notes: list[str] = Field(default_factory=list)


class CatalogItem(BaseModel):
    code: str
    description: str
    unit: str
    material: Decimal = Field(ge=0)
    labor: Decimal = Field(ge=0)
    # Extra material to buy, 0.10 = 10%. Labor is not charged on waste.
    waste: Decimal = Field(default=Decimal("0"), ge=0)


class PricedLine(BaseModel):
    code: str
    description: str
    quantity: Decimal
    unit: str
    total: Decimal
    reason: str


class Quote(BaseModel):
    status: Literal["ready", "needs_review"]
    lines: list[PricedLine]
    notes: list[str]
    total: Decimal
    # For the owner only, never shown to the customer.
    review_reasons: list[str]
    removed_sentences: list[str]
