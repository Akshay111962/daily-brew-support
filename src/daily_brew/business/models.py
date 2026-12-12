from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AvailabilityStatus = Literal["available", "low_stock", "out_of_stock"]
OutletStatus = Literal["open", "temporarily_closed"]
DiscountType = Literal["percent", "flat"]


class ProductRecord(BaseModel):
    id: str = Field(min_length=1)
    sku: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
    price_inr: float = Field(ge=0)
    original_price_inr: float = Field(ge=0)
    size: str = Field(min_length=1)
    caffeine_mg: int | None = Field(default=None, ge=0)
    caffeine_serving_size: str | None = None
    ingredients: str = Field(min_length=1)
    preparation_method: str = Field(min_length=1)
    storage_instructions: str = Field(min_length=1)
    stock_quantity: int = Field(ge=0)
    availability: AvailabilityStatus
    popularity_score: float = Field(ge=0, le=100)
    monthly_demo_sales: int = Field(ge=0)
    rating: float = Field(ge=0, le=5)
    review_count: int = Field(ge=0)
    is_demo_data: bool = True
    data_source: str = "synthetic_demo_catalogue"
    created_at: str = Field(min_length=1)
    updated_at: str = Field(min_length=1)


class OutletRecord(BaseModel):
    outlet_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    city: str = Field(min_length=1)
    locality: str = Field(min_length=1)
    demo_address: str = Field(min_length=1)
    opening_hours: str = Field(min_length=1)
    contact_placeholder: str = Field(min_length=1)
    available_products: list[str] = Field(default_factory=list)
    outlet_status: OutletStatus = "open"
    is_demo_data: bool = True


class OutletInventoryRecord(BaseModel):
    outlet_id: str = Field(min_length=1)
    product_id: str = Field(min_length=1)
    stock_quantity: int = Field(ge=0)
    availability: AvailabilityStatus
    updated_at: str = Field(min_length=1)


class OutletAvailabilityView(BaseModel):
    outlet: OutletRecord
    product_id: str
    product_name: str
    stock_quantity: int
    availability: AvailabilityStatus


class OfferRecord(BaseModel):
    offer_id: str = Field(min_length=1)
    code: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    discount_type: DiscountType
    discount_value: float = Field(gt=0)
    applicable_product_ids: list[str] = Field(default_factory=list)
    min_purchase_inr: float = Field(ge=0)
    valid_from: str = Field(min_length=1)
    valid_until: str = Field(min_length=1)
    eligibility: str = Field(min_length=1)
    is_demo_data: bool = True


class OfferEligibilityResult(BaseModel):
    offer: OfferRecord
    eligible: bool
    expired: bool
    discount_inr: float = 0.0
    final_total_inr: float = 0.0
    reason: str
