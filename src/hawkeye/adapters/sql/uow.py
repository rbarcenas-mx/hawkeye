from types import TracebackType
from typing import Self

from sqlalchemy.orm import Session

from hawkeye.adapters.sql.database import SessionLocal
from hawkeye.application.repositories import (
    CategoryRepository,
    PlatformRepository,
    ProductRepository,
    RunRepository,
    SnapshotRepository,
    ThresholdRepository,
)
from hawkeye.adapters.sql.repository import (
    SQLCategoryRepository,
    SQLPlatformRepository,
    SQLProductRepository,
    SQLRunRepository,
    SQLSnapshotRepository,
    SQLThresholdRepository,
)


class UnitOfWork:
    """Transaction context manager aggregating all repositories."""

    def __init__(self, session: Session | None = None) -> None:
        self._session = session or SessionLocal()
        self.products: ProductRepository = SQLProductRepository(self._session)
        self.snapshots: SnapshotRepository = SQLSnapshotRepository(self._session)
        self.runs: RunRepository = SQLRunRepository(self._session)
        self.categories: CategoryRepository = SQLCategoryRepository(self._session)
        self.platforms: PlatformRepository = SQLPlatformRepository(self._session)
        self.thresholds: ThresholdRepository = SQLThresholdRepository(self._session)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self._session.rollback()
        else:
            self._session.commit()
        self._session.close()

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def refresh(self, orm_instance: object) -> None:
        self._session.refresh(orm_instance)
