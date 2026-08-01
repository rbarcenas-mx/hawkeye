from abc import ABC, abstractmethod
from typing import List

from hawkeye.application.schemas import CategoryInfo, NormalizedProduct


class PlatformAdapter(ABC):
    """Contract that every e-commerce platform adapter must fulfill.

    The domain layer depends on this contract, not on concrete API clients.
    """

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Unique identifier for this platform (e.g., 'mercadolibre')."""

    @abstractmethod
    async def authenticate(self) -> None:
        """Obtain or refresh an access token for API calls."""

    @abstractmethod
    async def get_categories(self) -> List[CategoryInfo]:
        """Fetch all available categories from the platform."""

    @abstractmethod
    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> List[NormalizedProduct]:
        """Fetch items from a specific category."""

    @abstractmethod
    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        """Fetch full details for a single product."""
