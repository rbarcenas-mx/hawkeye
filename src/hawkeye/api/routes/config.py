from collections.abc import Generator
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import ThresholdOverride
from hawkeye.application.use_cases import ConfigurePlatform
from hawkeye.domain.models import Category, DiscountThreshold, ThresholdScope

router = APIRouter(prefix="/api/config", tags=["config"])
page_router = APIRouter(tags=["pages"])


class PlatformPayload(BaseModel):
    platform: str = "liverpool"
    category_ids: list[str] = []


class CategoryToggle(BaseModel):
    id: int
    active: bool


class CategoryTogglePayload(BaseModel):
    platform_id: int
    categories: list[CategoryToggle]


def get_uow() -> Generator[UnitOfWork, None, None]:
    with UnitOfWork() as uow:
        yield uow


@page_router.get("/config", response_class=HTMLResponse)
def config_page(request: Request) -> HTMLResponse:
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(request=request, name="config.html.j2", context={})


@page_router.get("/setup", response_class=HTMLResponse)
def setup_page(request: Request) -> HTMLResponse:
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(request=request, name="setup.html.j2", context={})


@router.get("")
def get_config(uow: UnitOfWork = Depends(get_uow)) -> dict[str, Any]:
    with uow:
        platforms = uow.platforms.find_active()
        categories: dict[str, list[dict[str, Any]]] = {}
        for platform in platforms:
            assert platform.id is not None
            categories[platform.name] = [
                {"id": c.id, "external_id": c.external_id, "name": c.name, "active": c.active}
                for c in uow.categories.find_active_by_platform(platform.id)
            ]
        # No credentials are exposed here on purpose.
        thresholds = [
            {
                "id": t.id,
                "scope": t.scope.value,
                "platform_id": t.platform_id,
                "category_id": t.category_id,
                "product_id": t.product_id,
                "discount_percentage": t.discount_percentage,
                "active": t.active,
            }
            for t in uow.thresholds.find_all()
        ]
        return {
            "platforms": [{"id": p.id, "name": p.name, "active": p.active} for p in platforms],
            "categories": categories,
            "thresholds": thresholds,
        }


@router.post("/platforms")
async def add_platform(
    payload: PlatformPayload,
    uow: UnitOfWork = Depends(get_uow),
) -> dict[str, Any]:
    return await ConfigurePlatform(uow).configure(payload.platform, payload.category_ids)


@router.post("/categories")
def update_categories(payload: CategoryTogglePayload, uow: UnitOfWork = Depends(get_uow)) -> dict[str, Any]:
    with uow:
        for entry in payload.categories:
            existing = uow.categories.find_by_id(entry.id)
            if existing is not None and existing.platform_id == payload.platform_id:
                uow.categories.upsert(
                    Category(
                        id=existing.id,
                        platform_id=existing.platform_id,
                        external_id=existing.external_id,
                        name=existing.name,
                        active=entry.active,
                    )
                )
    return {"ok": True}


@router.get("/thresholds")
def list_thresholds(uow: UnitOfWork = Depends(get_uow)) -> list[dict[str, Any]]:
    with uow:
        return [
            {
                "id": t.id,
                "scope": t.scope.value,
                "platform_id": t.platform_id,
                "category_id": t.category_id,
                "product_id": t.product_id,
                "discount_percentage": t.discount_percentage,
                "active": t.active,
            }
            for t in uow.thresholds.find_all()
        ]


@router.post("/thresholds")
def set_threshold(payload: ThresholdOverride, uow: UnitOfWork = Depends(get_uow)) -> dict[str, Any]:
    with uow:
        saved = uow.thresholds.save(
            DiscountThreshold(
                id=None,
                scope=ThresholdScope(payload.scope),
                platform_id=payload.platform_id,
                category_id=payload.category_id,
                product_id=payload.product_id,
                discount_percentage=payload.discount_percentage,
                created_at=datetime.now(timezone.utc),
                active=True,
            )
        )
        return {"id": saved.id, "scope": saved.scope.value, "discount_percentage": saved.discount_percentage}
