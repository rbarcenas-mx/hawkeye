from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator


class PriceHistoryPoint(BaseModel):
    date: datetime
    price: float
    is_deal: bool
    reference_type: str
    discount_percentage: float | None


class CategoryInfo(BaseModel):
    external_id: str
    name: str


class NormalizedProduct(BaseModel):
    external_id: str
    platform: str
    title: str
    url: str
    thumbnail_url: str | None
    current_price: float = Field(gt=0)
    official_reference_price: float | None = Field(default=None, gt=0)
    currency: str

    @field_validator("current_price", "official_reference_price", mode="before")
    @classmethod
    def _convert_decimal(cls, value: Any) -> Any:
        if isinstance(value, Decimal):
            return float(value)
        return value


class PlatformAdapter(BaseModel):
    """Pydantic model for platform configuration, not the ABC."""

    name: str
    active: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class ThresholdOverride(BaseModel):
    scope: str
    platform_id: int | None
    category_id: int | None
    product_id: int | None
    discount_percentage: float = Field(gt=0, le=100)


class RunSummary(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime | None
    status: str
    trigger: str
    error_count: int


class DealFilter(BaseModel):
    platform_id: int | None = None
    category_id: int | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    min_discount: float | None = None
    limit: int = 50
    offset: int = 0


class PriceHistoryPoint(BaseModel):
    date: datetime
    price: float
    is_deal: bool
    reference_type: str
    discount_percentage: float | None
