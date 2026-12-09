
import asyncio
import contextlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.db import Base, engine
from app.core import models  # noqa: F401
from app.core.config import settings

from app.modules.auth.router import router as auth
from app.modules.challenges.router import router as challenges
from app.modules.ai_mentor.router import router as ai
from app.modules.analytics.router import router as analytics

from app.modules.labs.router import (
    router as labs,
    reaper_loop as general_reaper_loop,
)

from app.modules.linux_labs.router import router as linux_labs
from app.modules.linux_labs.service import (
    reaper_loop as linux_reaper_loop,
)

from app.modules.web_labs.router import router as web_labs
from app.modules.deployments.router import router as deployments


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    general_task = asyncio.create_task(general_reaper_loop())
    linux_task = asyncio.create_task(linux_reaper_loop())

    tasks = (general_task, linux_task)

    try:
        yield
    finally:
        for task in tasks:
            task.cancel()

        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task


app = FastAPI(
    title="NEXIS | Cybersecurity Learning Backend",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        x.strip()
        for x in settings.nexis_cors_origins.split(",")
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth, prefix="/api/auth")
app.include_router(challenges, prefix="/api/challenges")
app.include_router(ai, prefix="/api/ai")
app.include_router(labs, prefix="/api/labs")
app.include_router(linux_labs, prefix="/api/linux-labs")
app.include_router(analytics, prefix="/api/analytics")
app.include_router(web_labs, prefix="/api/web-labs")
app.include_router(deployments, prefix="/api")


@app.get("/api/health", tags=["System"])
def health():
    return {
        "status": "ok",
        "service": "NEXIS Backend",
        "version": "0.1.0",
    }
