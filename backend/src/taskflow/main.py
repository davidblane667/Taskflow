from urllib.request import Request

from fastapi import FastAPI
from starlette.responses import JSONResponse

from taskflow.api import users, tasks
from taskflow.db import lifespan
from taskflow.errors import DomainError

app = FastAPI(lifespan=lifespan)

@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

app.include_router(users.router, tags=["users"])
app.include_router(tasks.router, tags=["tasks"])