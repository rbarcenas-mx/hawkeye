from datetime import datetime
from enum import Enum
from typing import Any


class PlatformName(str, Enum):
    LIVERPOOL = "liverpool"
    MERCADOLIBRE = "mercadolibre"  # deferred


class ReferenceType(str, Enum):
    OFFICIAL = "official"
    HISTORICAL_MAX = "historical_max"


class RunStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    QUEUED = "queued"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ThresholdScope(str, Enum):
    GLOBAL = "global"
    PLATFORM = "platform"
    CATEGORY = "category"
    PRODUCT = "product"


class EquivalenceStatus(str, Enum):
    SUGGESTED = "suggested"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class EquivalenceOrigin(str, Enum):
    AUTOMATIC = "automatic"
    MANUAL = "manual"


class Platform:
    def __init__(
        self,
        id: int | None,
        name: str,
        active: bool,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.id = id
        self.name = name
        self.active = active
        self.config = config or {}


class Category:
    def __init__(
        self,
        id: int | None,
        platform_id: int,
        external_id: str,
        name: str,
        active: bool,
    ) -> None:
        self.id = id
        self.platform_id = platform_id
        self.external_id = external_id
        self.name = name
        self.active = active


class Product:
    def __init__(
        self,
        id: int | None,
        platform_id: int,
        external_id: str,
        name: str,
        url: str,
        thumbnail_url: str | None,
        current_price: float,
        max_historical_price: float,
        first_seen: datetime,
        last_seen: datetime,
        active: bool,
        metadata: dict[str, Any] | None = None,
        target_resale_price: float | None = None,
        brand: str | None = None,
    ) -> None:
        self.id = id
        self.platform_id = platform_id
        self.external_id = external_id
        self.name = name
        self.brand = brand
        self.url = url
        self.thumbnail_url = thumbnail_url
        self.current_price = current_price
        self.max_historical_price = max_historical_price
        self.target_resale_price = target_resale_price
        self.first_seen = first_seen
        self.last_seen = last_seen
        self.active = active
        self.metadata = metadata or {}


class PriceSnapshot:
    def __init__(
        self,
        id: int | None,
        product_id: int,
        category_id: int,
        run_id: int,
        timestamp: datetime,
        price: float,
        official_reference_price: float | None,
        reference_type: ReferenceType,
        reference_price_final: float,
        discount_percentage: float | None,
        is_deal: bool,
        raw_json: str | None,
    ) -> None:
        self.id = id
        self.product_id = product_id
        self.category_id = category_id
        self.run_id = run_id
        self.timestamp = timestamp
        self.price = price
        self.official_reference_price = official_reference_price
        self.reference_type = reference_type
        self.reference_price_final = reference_price_final
        self.discount_percentage = discount_percentage
        self.is_deal = is_deal
        self.raw_json = raw_json


class DiscountThreshold:
    def __init__(
        self,
        id: int | None,
        scope: ThresholdScope,
        platform_id: int | None,
        category_id: int | None,
        product_id: int | None,
        discount_percentage: float,
        created_at: datetime,
        active: bool,
    ) -> None:
        self.id = id
        self.scope = scope
        self.platform_id = platform_id
        self.category_id = category_id
        self.product_id = product_id
        self.discount_percentage = discount_percentage
        self.created_at = created_at
        self.active = active


class Run:
    def __init__(
        self,
        id: int | None,
        started_at: datetime,
        finished_at: datetime | None,
        status: RunStatus,
        errors: list[dict[str, Any]],
        trigger: str,
    ) -> None:
        self.id = id
        self.started_at = started_at
        self.finished_at = finished_at
        self.status = status
        self.errors = errors
        self.trigger = trigger


class Equivalence:
    """Deferred entity; not used in the MVP."""

    def __init__(
        self,
        id: int | None,
        product_a_id: int,
        product_b_id: int,
        status: EquivalenceStatus,
        origin: EquivalenceOrigin,
        confidence: float | None,
        created_at: datetime,
        resolved_at: datetime | None,
    ) -> None:
        self.id = id
        self.product_a_id = product_a_id
        self.product_b_id = product_b_id
        self.status = status
        self.origin = origin
        self.confidence = confidence
        self.created_at = created_at
        self.resolved_at = resolved_at
