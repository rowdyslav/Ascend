import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.routes import ROUTERS
from app.core.db import close_db, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ascend.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    client = await init_db()
    try:
        yield
    finally:
        close_db(client)


app = FastAPI(title="ASCEND API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error request_id=%s path=%s", request_id, request.url.path)
        raise
    response.headers["X-Request-ID"] = request_id
    return response


for route in ROUTERS:
    app.include_router(route)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
