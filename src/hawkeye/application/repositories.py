from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from hawkeye.application.schemas import DealFilter
from hawkeye.application.schemas import PriceHistoryPoint
from hawkeye.domain.models import (
    Category,
    DiscountThreshold,
    Platform,
    PriceSnapshot,
    Product,
    Run,
)


class ProductRepository(ABC):
    @abstractmethod
    def upsert_by_external_id(self, product: Product) -> Product:
        """Insert or update a product by (platform_id, external_id)."""

    @abstractmethod
    def find_by_id(self, product_id: int) -> Product | None:
        """Find a product by its internal id."""

    @abstractmethod
    def update_max_historical(self, product_id: int, new_max: float) -> None:
        """Update max_historical_price if new_max is higher (never lowers it)."""


class SnapshotRepository(ABC):
    @abstractmethod
    def insert(self, snapshot: PriceSnapshot) -> PriceSnapshot:
        """Insert a new price snapshot (immutable)."""

    @abstractmethod
    def find_history_by_product(self, product_id: int) -> list[PriceHistoryPoint]:
        """Return all snapshots for a product in chronological order."""

    @abstractmethod
    def find_deals(self, filter: DealFilter) -> list[dict[str, Any]]:
        """Return deals matching the filter with joined product/category data."""


class RunRepository(ABC):
    @abstractmethod
    def create(self, trigger: str) -> Run:
        """Create a new run with status in_progress."""

    @abstractmethod
    def find_in_progress(self) -> Run | None:
        """Return an in-progress run if it is not stale (started < 2h ago)."""

    @abstractmethod
    def find_stale_locks(self, max_age_seconds: int = 7200) -> list[Run]:
        """Return in-progress runs older than max_age_seconds."""

    @abstractmethod
    def mark_failed(self, run_id: int, errors: list[dict[str, Any]]) -> None:
        """Mark a run as failed."""

    @abstractmethod
    def mark_completed(self, run_id: int, errors: list[dict[str, Any]]) -> None:
        """Mark a run as completed (or partial if errors present)."""

    @abstractmethod
    def find_all(self, limit: int = 50) -> list[Run]:
        """Return recent runs ordered by started_at desc."""


class CategoryRepository(ABC):
    @abstractmethod
    def find_active_by_platform(self, platform_id: int) -> list[Category]:
        """Return active categories for a platform."""

    @abstractmethod
    def find_by_id(self, category_id: int) -> Category | None:
        """Return a category by internal id regardless of active status."""

    @abstractmethod
    def upsert(self, category: Category) -> Category:
        """Insert or update a category by (platform_id, external_id)."""


class PlatformRepository(ABC):
    @abstractmethod
    def find_active(self) -> list[Platform]:
        """Return active platforms."""

    @abstractmethod
    def upsert(self, platform: Platform) -> Platform:
        """Insert or update a platform by name."""


class ThresholdRepository(ABC):
    @abstractmethod
    def find_applicable(
        self,
        platform_id: int,
        category_id: int | None,
        product_id: int | None,
    ) -> DiscountThreshold:
        """Return the most specific active threshold, or global default."""

    @abstractmethod
    def save(self, threshold: DiscountThreshold) -> DiscountThreshold:
        """Insert or update a threshold."""

    @abstractmethod
    def find_all(self) -> list[DiscountThreshold]:
        """Return all thresholds."""

    @abstractmethod
    def find_all_active(self) -> list[DiscountThreshold]:
        """Return all active thresholds, most recent first."""
