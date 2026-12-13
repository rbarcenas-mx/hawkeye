from datetime import datetime
from collections.abc import Generator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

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
    q: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    min_discount: float | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    uow: UnitOfWork = Depends(get_uow),
) -> dict[str, Any]:
    filter = DealFilter(
        platform_id=platform_id,
        category_id=category_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
        min_discount=min_discount,
        limit=limit,
        offset=offset,
    )
    deals = GetOffers(uow).run(filter)
    return {"total": deals[0]["total"] if deals else 0, "results": deals}
