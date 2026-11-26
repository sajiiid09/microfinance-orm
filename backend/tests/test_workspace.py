"""Integration checks against the seeded local Supabase stack."""

import os
from pathlib import Path

import httpx
import psycopg
import pytest
from dotenv import dotenv_values, load_dotenv
from fastapi.testclient import TestClient

from mf_orm.main import app
from mf_orm.seed import DEMO_PASSWORD

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def stack():
    load_dotenv(ROOT / "backend/.env")
    config = dotenv_values(ROOT / "frontend/.env.local")
    issuer = os.environ["MF_ORM_AUTH_ISSUER"]
    assert issuer == "http://127.0.0.1:55321/auth/v1"
    with TestClient(app) as api, httpx.Client(
        base_url=issuer,
        headers={"apikey": config["VITE_SUPABASE_PUBLISHABLE_KEY"]},
        timeout=5,
    ) as auth:
        yield api, auth


def test_health_and_auth_required(stack):
    api, _ = stack
    assert api.get("/api/v1/health").json() == {"status": "ok"}
    assert api.get("/api/v1/workspace").status_code == 401
    assert api.get("/api/v1/workspace", headers={"Authorization": "Bearer invalid"}).status_code == 401


@pytest.mark.parametrize(("alias", "role", "offices"), [
    ("credit", "credit_officer", ["BR-MIR"]),
    ("cashier", "cashier", ["BR-MIR"]),
    ("supervisor", "supervisor", ["BR-MIR"]),
    ("accountant", "accountant", ["BR-SAV"]),
    ("regional", "regional_manager", ["REG-DHK", "BR-MIR", "BR-SAV"]),
    ("head", "head_office", ["HQ", "REG-DHK", "BR-MIR", "BR-SAV"]),
    ("specialist", "specialist", ["BR-MIR"]),
    ("savar-credit", "credit_officer", ["BR-SAV"]),
    ("admin", "administrator", ["HQ", "REG-DHK", "BR-MIR", "BR-SAV"]),
])
def test_workspace_scope(stack, alias, role, offices):
    api, auth = stack
    signed_in = auth.post("/token", params={"grant_type": "password"}, json={
        "email": f"{alias}@mf-orm.example", "password": DEMO_PASSWORD,
    })
    signed_in.raise_for_status()
    token = signed_in.json()["access_token"]
    response = api.get("/api/v1/workspace", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    workspace = response.json()
    assert workspace["role"] == role
    assert [office["code"] for office in workspace["offices"]] == offices
    assert all(office["name_bn"] for office in workspace["offices"])


def test_runtime_role_cannot_write(stack):
    with psycopg.connect(os.environ["MF_ORM_DATABASE_URL"]) as database:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            database.execute("update mf_orm.staff set active = false where false")


def test_signed_nonstaff_token_is_denied(stack):
    from datetime import datetime, timedelta, timezone
    from uuid import uuid4

    import jwt

    api, _ = stack
    secret = os.environ.get("MF_ORM_LOCAL_JWT_SECRET")
    if not secret:
        pytest.skip("Local shared signing key unavailable")
    claims = {
        "sub": str(uuid4()),
        "iss": os.environ["MF_ORM_AUTH_ISSUER"],
        "aud": "authenticated",
        "role": "authenticated",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=1),
    }
    token = jwt.encode(claims, secret, algorithm="HS256")
    result = api.get("/api/v1/workspace", headers={"Authorization": f"Bearer {token}"})
    assert result.status_code == 403
    assert result.json()["detail"] == "staff_access_required"
