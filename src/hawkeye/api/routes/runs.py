from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.use_cases import ExploreAndDetectDeals, GetRunHistory

router = APIRouter(tags=["runs"])


def get_uow() -> UnitOfWork:
    with UnitOfWork() as uow:
        yield uow


@router.post("/api/run")
async def trigger_run(uow: UnitOfWork = Depends(get_uow)) -> dict:
    result = await ExploreAndDetectDeals(uow).run(trigger="manual")
    return {"run_id": result["run_id"]}


@router.get("/api/runs")
def list_runs(uow: UnitOfWork = Depends(get_uow)) -> list[dict]:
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
    return request.app.state.templates.TemplateResponse(
        request=request, name="runs.html.j2", context={"runs": rows}
    )
