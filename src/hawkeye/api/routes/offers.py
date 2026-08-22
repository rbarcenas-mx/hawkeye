from datetime import datetime
from collections.abc import Generator
from typing import Any

from fastapi import APIRouter, Depends

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import DealFilter
from hawkeye.application.use_cases import GetOffers

router = APIRouter(prefix="/api/offers", tags=["offers"])


def get_uow() -> Generator[UnitOfWork, None, None]:
    with UnitOfWork() as uow:
        yield uow


@router.get("")
def list_offers(
    platform_id: int | None = None,
    category_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    min_discount: float | None = None,
    limit: int = 50,
    offset: int = 0,
    uow: UnitOfWork = Depends(get_uow),
) -> dict[str, Any]:
    def _parse(value: str | None) -> datetime | None:
        return datetime.fromisoformat(value) if value else None

    filter = DealFilter(
        platform_id=platform_id,
        category_id=category_id,
        date_from=_parse(date_from),
        date_to=_parse(date_to),
        min_discount=min_discount,
        limit=limit,
        offset=offset,
    )
    deals = GetOffers(uow).run(filter)
    return {"total": deals[0]["total"] if deals else 0, "results": deals}
