"""FastAPI application entrypoint.

For M0 this exposes a single liveness endpoint, `GET /health`. Feature routers
(documents, search, chat) are mounted here as later milestones land.
"""

from fastapi import FastAPI
from pydantic import BaseModel

from radar.config import settings

app = FastAPI(title=settings.app_name, version="0.1.0")


class Health(BaseModel):
    status: str
    service: str


@app.get("/health", response_model=Health)
def health() -> Health:
    """Liveness probe. Returns OK when the API process is up."""
    return Health(status="ok", service=settings.app_name)
