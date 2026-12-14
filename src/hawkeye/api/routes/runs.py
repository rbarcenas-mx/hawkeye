from collections.abc import Generator
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.use_cases import ExploreAndDetectDeals, GetRunHistory
from hawkeye.config import get_settings

router = APIRouter(tags=["runs"])


def get_uow() -> Generator[UnitOfWork, None, None]:
    with UnitOfWork() as uow:
        yield uow


@router.post("/api/run")
async def trigger_run(uow: UnitOfWork = Depends(get_uow)) -> dict[str, Any]:
    result = await ExploreAndDetectDeals(uow, search_profile=get_settings().search_profile()).run(trigger="manual")
    return {"run_id": result["run_id"]}


@router.get("/api/runs")
def list_runs(uow: UnitOfWork = Depends(get_uow)) -> list[dict[str, Any]]:
    runs = GetRunHistory(uow).run()
    return [
        {
            "id": r.id,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            "status": r.status.value,
            "trigger": r.trigger,
            "error_count": len(r.errors),
        }
        for r in runs
    ]


@router.get("/runs", response_class=HTMLResponse)
def runs_page(request: Request, uow: UnitOfWork = Depends(get_uow)) -> HTMLResponse:
    runs = GetRunHistory(uow).run()
    rows = [
        {
            "id": r.id,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "status": r.status.value,
            "trigger": r.trigger,
            "errors": r.errors,
        }
        for r in runs
    ]
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request, name="runs.html.j2", context={"runs": rows}
    )
