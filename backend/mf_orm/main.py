from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI
from psycopg.rows import dict_row

from .identity import Settings, Workspace, load_workspace, settings, staff_id
from .operations import router

app = FastAPI(title="MF-ORM")
app.include_router(router)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/workspace")
def workspace(
    user_id: Annotated[UUID, Depends(staff_id)],
    config: Annotated[Settings, Depends(settings)],
) -> Workspace:
    with psycopg.connect(config.database_url, row_factory=dict_row, connect_timeout=5) as connection:
        return load_workspace(connection, user_id)
