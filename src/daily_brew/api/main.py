from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI

from daily_brew.core.config import Settings
from daily_brew.core.logging import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings.load()
    logger = configure_logging(settings.log_level)
    logger.info("Application started")
    try:
        yield
    finally:
        logger.info("Application stopped")


app = FastAPI(title="Daily Brew", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, Literal["ok"]]:
    return {"status": "ok"}
