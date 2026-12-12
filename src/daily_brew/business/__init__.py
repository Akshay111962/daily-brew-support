"""Fictional demo business catalogue, outlets, offers, and inventory for Brew Buddy."""

from daily_brew.business.models import (
    AvailabilityStatus,
    OfferEligibilityResult,
    OfferRecord,
    OutletAvailabilityView,
    OutletInventoryRecord,
    OutletRecord,
    ProductRecord,
)
from daily_brew.business.repository import DEFAULT_BUSINESS_DB_PATH, BusinessRepository
from daily_brew.business.service import BusinessQueryResponse, BusinessService

__all__ = [
    "AvailabilityStatus",
    "BusinessQueryResponse",
    "BusinessRepository",
    "BusinessService",
    "DEFAULT_BUSINESS_DB_PATH",
    "OfferEligibilityResult",
    "OfferRecord",
    "OutletAvailabilityView",
    "OutletInventoryRecord",
    "OutletRecord",
    "ProductRecord",
]
