import json
from collections.abc import Generator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.use_cases import GetProductHistory

router = APIRouter()


def get_uow() -> Generator[UnitOfWork, None, None]:
    with UnitOfWork() as uow:
        yield uow


@router.get("/api/products/{product_id}/history")
def product_history(product_id: int, uow: UnitOfWork = Depends(get_uow)) -> list[dict[str, Any]]:
    points = GetProductHistory(uow).run(product_id)
    return [
        {
            "date": p.date.isoformat(),
            "price": p.price,
            "is_deal": p.is_deal,
            "reference_type": p.reference_type,
            "discount_percentage": p.discount_percentage,
        }
        for p in points
    ]


@router.get("/products/{product_id}", response_class=HTMLResponse)
def product_detail(request: Request, product_id: int, uow: UnitOfWork = Depends(get_uow)) -> HTMLResponse:
    with uow:
        product = uow.products.find_by_id(product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        points = GetProductHistory(uow).run(product_id)

    history = [
        {
            "date": p.date.isoformat(),
            "price": p.price,
            "is_deal": p.is_deal,
            "reference_type": p.reference_type,
            "discount_percentage": p.discount_percentage,
        }
        for p in points
    ]
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="product_detail.html.j2",
        context={"product": product, "history_json": json.dumps(history)},
    )
