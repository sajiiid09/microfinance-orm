import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from psycopg.rows import dict_row

from .identity import Settings, Workspace, load_workspace, settings, staff_id
from .operations import router
from .release_gate import verify

@asynccontextmanager
async def lifespan(_app):
    if os.environ.get("MF_ORM_ENV") == "production":
        try:
            evidence = json.loads(Path(os.environ["MF_ORM_RELEASE_EVIDENCE"]).read_text())
        except (KeyError, OSError, ValueError):
            raise RuntimeError("Production startup requires release evidence") from None
        failures = verify(evidence, os.environ)
        if failures:
            raise RuntimeError("Production startup blocked: " + " ".join(failures))
    yield


app = FastAPI(title="MF-ORM", lifespan=lifespan)
app.include_router(router)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/readiness")
def readiness(config: Annotated[Settings, Depends(settings)]) -> dict[str, str]:
    try:
        with psycopg.connect(config.database_url, connect_timeout=5, prepare_threshold=None) as connection:
            connection.execute("select 1 from mf_orm.recovery_history limit 1")
    except psycopg.Error as error:
        raise HTTPException(503, "database_not_ready") from error
    return {"status": "ready"}


@app.get("/api/v1/workspace")
def workspace(
    user_id: Annotated[UUID, Depends(staff_id)],
    config: Annotated[Settings, Depends(settings)],
) -> Workspace:
    with psycopg.connect(
        config.database_url, row_factory=dict_row, connect_timeout=5, prepare_threshold=None
    ) as connection:
        return load_workspace(connection, user_id)
