import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated
from urllib.parse import urlparse
from uuid import UUID

import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.rows import dict_row
from pydantic import BaseModel

app = FastAPI(title="MF-ORM")
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Settings:
    database_url: str
    issuer: str
    local_jwt_secret: str | None


class Office(BaseModel):
    code: str
    name_en: str
    name_bn: str
    kind: str
    parent_code: str | None


class Workspace(BaseModel):
    display_name: str
    role: str
    office_code: str
    offices: list[Office]


@lru_cache
def settings() -> Settings:
    issuer = os.environ["MF_ORM_AUTH_ISSUER"].rstrip("/")
    secret = os.environ.get("MF_ORM_LOCAL_JWT_SECRET")
    if secret and urlparse(issuer).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Shared JWT verification is only supported for local Auth")
    return Settings(os.environ["MF_ORM_DATABASE_URL"], issuer, secret)


@lru_cache
def signing_keys(issuer: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=5)


def staff_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    config: Annotated[Settings, Depends(settings)],
) -> UUID:
    if credentials is None:
        raise HTTPException(401, "authentication_required", {"WWW-Authenticate": "Bearer"})
    token = credentials.credentials
    try:
        algorithm = jwt.get_unverified_header(token).get("alg")
        if algorithm == "HS256" and config.local_jwt_secret:
            key = config.local_jwt_secret
            algorithms = ["HS256"]
        else:
            algorithms = ["ES256", "RS256"]
            if algorithm not in algorithms:
                raise jwt.InvalidAlgorithmError()
            key = signing_keys(config.issuer).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=algorithms, issuer=config.issuer,
                            audience="authenticated", options={"require": ["exp", "sub"]})
        if claims.get("role") != "authenticated" or claims.get("is_anonymous") is True:
            raise jwt.InvalidTokenError()
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, ValueError) as error:
        raise HTTPException(401, "invalid_token", {"WWW-Authenticate": "Bearer"}) from error


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/workspace")
def workspace(
    user_id: Annotated[UUID, Depends(staff_id)],
    config: Annotated[Settings, Depends(settings)],
) -> Workspace:
    with psycopg.connect(config.database_url, row_factory=dict_row, connect_timeout=5) as connection:
        staff = connection.execute(
            "select display_name, role, office_code from mf_orm.staff where user_id = %s and active",
            (user_id,),
        ).fetchone()
        if staff is None:
            raise HTTPException(403, "staff_access_required")
        offices = connection.execute(
            """
            with recursive scope as (
                select * from mf_orm.offices where code = %s
                union
                select child.* from mf_orm.offices child
                join scope on child.parent_code = scope.code
                where %s
            )
            select * from scope order by case kind when 'head_office' then 0
                when 'region' then 1 else 2 end, code
            """,
            (staff["office_code"], staff["role"] in {"administrator", "head_office", "regional_manager"}),
        ).fetchall()
    return Workspace(**staff, offices=[Office(**office) for office in offices])
