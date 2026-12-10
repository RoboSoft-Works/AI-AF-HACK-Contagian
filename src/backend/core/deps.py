from typing import Annotated, Iterator

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from jobs.scheduler import Scheduler


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


def get_scheduler(request: Request) -> Scheduler:
    return request.app.state.scheduler


SessionDep = Annotated[Session, Depends(get_session)]
SchedulerDep = Annotated[Scheduler, Depends(get_scheduler)]


def get_or_404(session: Session, model, id_: str):
    row = session.get(model, id_)
    if not row:
        raise HTTPException(404, f"{model.__name__.lower()} not found")
    return row
