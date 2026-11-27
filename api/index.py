"""Vercel Python Serverless entrypoint exposing the MF-ORM FastAPI ASGI app."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from mf_orm.main import app  # noqa: E402, F401
