from collections.abc import Generator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import DealFilter
from hawkeye.application.use_cases import GetOffers

router = APIRouter()


def get_uow() -> Generator[UnitOfWork, None, None]:
    with UnitOfWork() as uow:
        yield uow


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, uow: UnitOfWork = Depends(get_uow)) -> HTMLResponse:
    deals = GetOffers(uow).run(DealFilter())
    for d in deals:
        d["timestamp"] = d["timestamp"].isoformat()
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html.j2",
        context={"deals": deals},
    )
