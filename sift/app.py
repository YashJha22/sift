import csv
import io
import time
from collections import defaultdict
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from sift.db import OptimizationRun, SessionLocal, init_db
from sift.optimizer import (
    build_word_diff,
    classify_task_and_model,
    compress_prompt,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
)
from sift.scanner import scan_github_repo

app = FastAPI(title="Sift", version="0.1.0")
init_db()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

RATE_LIMIT_MAX = 20
RATE_LIMIT_WINDOW_S = 60.0
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"
    )
    return resp


def enforce_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_S
    recent = [t for t in _rate_buckets[ip] if t > cutoff]
    if len(recent) >= RATE_LIMIT_MAX:
        _rate_buckets[ip] = recent
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again shortly.")
    recent.append(now)
    _rate_buckets[ip] = recent


def safe_csv_cell(value: object) -> object:
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class OptimizeRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=25_000)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)


class DiffSegment(BaseModel):
    kind: Literal["equal", "delete", "insert"]
    text: str


class ConstraintCheck(BaseModel):
    score_pct: float
    preserved: list[str]
    missing: list[str]


class ModelAdviceOut(BaseModel):
    task_type: str
    capabilities: list[str]
    recommended_model: str
    rationale: str


class ScanRepoRequest(BaseModel):
    repo_url: str = Field(..., min_length=15, max_length=300)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
